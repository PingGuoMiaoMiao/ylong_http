// Copyright (c) 2023 Huawei Device Co., Ltd.
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#![cfg(all(
    feature = "async",
    feature = "http1_1",
    feature = "__tls",
    feature = "tokio_base"
))]

use std::path::{Path, PathBuf};
use std::pin::Pin;

use openssl::ssl::{Ssl, SslAcceptor, SslFiletype, SslMethod, SslVerifyMode};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;
use tokio_openssl::SslStream;
use ylong_http_client::async_impl::{Body, Client};
use ylong_http_client::{Proxy, TlsFileType};

fn tls_acceptor(cert: &Path, key: &Path, root_ca: &Path) -> SslAcceptor {
    let mut acceptor =
        SslAcceptor::mozilla_intermediate(SslMethod::tls()).expect("SslAcceptorBuilder error");
    acceptor
        .set_session_id_context(b"proxy-test")
        .expect("Set session id error");
    acceptor
        .set_private_key_file(key, SslFiletype::PEM)
        .expect("Set private key error");
    acceptor
        .set_certificate_chain_file(cert)
        .expect("Set cert error");
    acceptor.set_ca_file(root_ca).expect("Set CA error");
    acceptor.set_verify(SslVerifyMode::PEER | SslVerifyMode::FAIL_IF_NO_PEER_CERT);
    acceptor.build()
}

fn test_file(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests")
        .join("file")
        .join(name)
}

async fn read_http_message<S>(stream: &mut S, body_len: usize) -> Vec<u8>
where
    S: AsyncRead + Unpin,
{
    let mut buf = Vec::new();
    let mut chunk = [0u8; 1024];

    loop {
        let read = stream.read(&mut chunk).await.expect("Read request failed");
        assert_ne!(read, 0, "Unexpected EOF while reading HTTP message");
        buf.extend_from_slice(&chunk[..read]);

        if let Some(pos) = buf.windows(4).position(|window| window == b"\r\n\r\n") {
            let body_start = pos + 4;
            if buf.len() >= body_start + body_len {
                return buf;
            }
        }
    }
}

#[test]
fn sdv_async_https_proxy_tunnel_with_mutual_tls() {
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .expect("Build runtime failed");

    runtime.block_on(async {
        let cert = test_file("cert.pem");
        let key = test_file("key.pem");
        let root_ca = test_file("root-ca.pem");
        let target_port = 9443u16;

        let outer_acceptor = tls_acceptor(cert.as_path(), key.as_path(), root_ca.as_path());
        let inner_acceptor = tls_acceptor(cert.as_path(), key.as_path(), root_ca.as_path());

        let listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("Proxy bind failed");
        let proxy_port = listener.local_addr().expect("Get proxy addr failed").port();

        let server = tokio::spawn(async move {
            let (stream, _) = listener.accept().await.expect("Proxy accept failed");

            let ssl = Ssl::new(outer_acceptor.context()).expect("Outer SSL create failed");
            let mut outer = SslStream::new(ssl, stream).expect("Outer SslStream create failed");
            Pin::new(&mut outer)
                .accept()
                .await
                .expect("Outer TLS accept failed");
            assert!(outer.ssl().peer_certificate().is_some());

            let connect = read_http_message(&mut outer, 0).await;
            let connect_text = String::from_utf8_lossy(connect.as_slice());
            let expected_connect = format!(
                "CONNECT 127.0.0.1:{target_port} HTTP/1.1\r\nHost: 127.0.0.1:{target_port}\r\n"
            );
            assert!(
                connect_text.starts_with(expected_connect.as_str()),
                "Incorrect CONNECT request: {connect_text}"
            );

            outer
                .write_all(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                .await
                .expect("Proxy CONNECT response failed");

            let ssl = Ssl::new(inner_acceptor.context()).expect("Inner SSL create failed");
            let mut inner = SslStream::new(ssl, outer).expect("Inner SslStream create failed");
            Pin::new(&mut inner)
                .accept()
                .await
                .expect("Inner TLS accept failed");
            assert!(inner.ssl().peer_certificate().is_some());

            let request = read_http_message(&mut inner, 5).await;
            let request_text = String::from_utf8_lossy(request.as_slice());
            assert!(
                request_text.starts_with("POST /secure HTTP/1.1\r\n"),
                "Incorrect tunneled request-line: {request_text}"
            );
            assert!(
                request_text.contains(format!("host:127.0.0.1:{target_port}\r\n").as_str()),
                "Incorrect tunneled host header: {request_text}"
            );
            assert!(
                request_text.contains("content-length:5\r\n"),
                "Incorrect tunneled content-length: {request_text}"
            );
            assert!(
                request.ends_with(b"hello"),
                "Incorrect tunneled request body: {request_text}"
            );

            inner
                .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
                .await
                .expect("Target response failed");
        });

        let proxy = Proxy::https(format!("http://127.0.0.1:{proxy_port}").as_str())
            .via_https()
            .proxy_tls_ca_file(root_ca.to_str().expect("Root CA path invalid"))
            .proxy_tls_certificate_chain_file(cert.to_str().expect("Cert path invalid"))
            .proxy_tls_private_key_file(key.to_str().expect("Key path invalid"), TlsFileType::PEM)
            .proxy_danger_accept_invalid_hostnames(true)
            .build()
            .expect("Proxy build failed");

        let client = Client::builder()
            .http1_only()
            .proxy(proxy)
            .tls_ca_file(root_ca.to_str().expect("Root CA path invalid"))
            .tls_certificate_file(cert.to_str().expect("Cert path invalid"), TlsFileType::PEM)
            .tls_private_key_file(key.to_str().expect("Key path invalid"), TlsFileType::PEM)
            .danger_accept_invalid_hostnames(true)
            .build()
            .expect("Client build failed");

        let request = ylong_http_client::async_impl::Request::builder()
            .method("POST")
            .url(format!("https://127.0.0.1:{target_port}/secure").as_str())
            .header("Content-Length", "5")
            .body(Body::slice("hello".as_bytes()))
            .expect("Request build failed");

        let mut response = client.request(request).await.expect("Request send failed");
        assert_eq!(response.status().as_u16(), 200);
        assert_eq!(response.version().as_str(), "HTTP/1.1");

        let mut buf = [0u8; 16];
        let size = response.data(&mut buf).await.expect("Read body failed");
        assert_eq!(&buf[..size], b"ok");
        assert_eq!(response.data(&mut buf).await.expect("Read eof failed"), 0);

        server.await.expect("Server join failed");
    });
}
