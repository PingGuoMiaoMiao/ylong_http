from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "ylong_http_https_proxy_proposal.docx"

TITLE = "ylong_http 客户端 HTTPS 代理与双向 TLS 改造方案"
SUBTITLE = "基于真实仓库实现的比赛提交版技术方案"


INTRO = [
    "本方案文档面向作品评审场景，基于 ylong_http 真实仓库中的实现整理而成。当前实现已经为 ylong_http_client 增加了独立的 HTTPS 代理配置入口，并同时支持客户端到 HTTPS 代理服务器、客户端到目标 HTTPS 服务器两段链路的 TLS 与双向认证配置。",
    "本次改造不是单点补丁，而是围绕配置边界、连接建立路径、 OpenSSL 适配、连接复用、示例、文档与测试的一次整体联动交付。目标是在不破坏既有代理选择语义的前提下，让 HTTPS 代理成为可以公开使用、可以验证、可以演示、可以持续维护的正式能力。",
]

PROBLEMS = [
    "原有代理能力可以决定哪些请求走代理，但 HTTPS 代理传输缺少新的独立配置入口。",
    "HTTPS 代理链路与目标 HTTPS 服务链路是两段不同的安全边界，证书、私钥和 CA 不能混为一层配置。",
    "如果只改一个连接器分支而不补齐 async、sync、文档、示例和测试，功能就无法作为可评审成品交付。",
]

DESIGN = [
    "方案设计的核心是把“代理选择”与“代理传输安全”解耦，同时保留原有 Proxy::http、Proxy::https 和 Proxy::all 的语义。Proxy 仍然只负责匹配请求是否应当进入代理路径，而 ProxyBuilder 则增加 via_https 与 proxy_tls_* 系列接口，用于定义 client -> proxy 这一段连接是否使用 TLS，以及是否附带代理侧双向认证材料。",
    "与之对应，ClientBuilder 上的 tls_ca_file、tls_certificate_file、tls_certificate_chain_file 和 tls_private_key_file 继续只作用于 client -> target 这一段 HTTPS 连接。这样一来，代理链路证书与目标服务证书不会互相污染，HTTPS 代理与目标 HTTPS 服务都可以独立配置各自的 CA、证书链、私钥、TLS 版本与握手策略。",
    "连接建立顺序也按边界拆清楚：命中代理后，客户端先建立到代理服务器的 TCP 连接；如果代理传输被声明为 HTTPS，则先完成 client -> proxy 的 TLS 握手；当目标请求本身是 HTTPS 时，再通过 CONNECT 建立隧道，隧道成功后继续对目标站点执行 client -> target 的 TLS 握手。该顺序与真实网络语义一致，也便于在测试中分别覆盖两段链路。",
]

IMPLEMENTATION_ROWS = [
    [
        "公开 API",
        "ProxyBuilder::via_https 与 proxy_tls_*；ClientBuilder::tls_*",
        "ylong_http_client/src/util/config/settings.rs\nylong_http_client/src/async_impl/client.rs\nylong_http_client/src/sync_impl/client.rs",
        "把代理链路 TLS 与目标链路 TLS 拆成两个清晰入口",
    ],
    [
        "异步链路",
        "HTTPS proxy TLS、CONNECT、目标站 TLS、混合流封装",
        "ylong_http_client/src/async_impl/connector/mod.rs\nylong_http_client/src/async_impl/mix.rs\nylong_http_client/src/async_impl/ssl_stream/*",
        "异步 HTTPS 代理与目标 HTTPS 握手都已打通",
    ],
    [
        "同步链路",
        "HTTPS proxy TLS、CONNECT、目标站 TLS",
        "ylong_http_client/src/sync_impl/connector.rs\nylong_http_client/src/sync_impl/ssl_stream.rs",
        "同步客户端与异步客户端保持同等功能边界",
    ],
    [
        "TLS 适配",
        "证书链与私钥文件加载",
        "ylong_http_client/src/util/c_openssl/adapter.rs\nylong_http_client/src/util/c_openssl/ssl/ctx.rs\nylong_http_client/src/util/c_openssl/ffi/ssl.rs",
        "代理侧和目标侧 mTLS 都具备私钥与证书链加载能力",
    ],
    [
        "连接池与复用",
        "连接池 key 增加 proxy 维度",
        "ylong_http_client/src/async_impl/pool.rs\nylong_http_client/src/sync_impl/pool.rs\nylong_http_client/src/util/pool.rs",
        "避免不同代理路径复用到错误连接",
    ],
    [
        "外部可用性",
        "README、user guide、crate 文档、示例、测试补齐",
        "README.md\ndocs/user_guide.md\nylong_http_client/examples/*\nylong_http_client/tests/*",
        "功能不仅能编译，还能被外部用户理解、复现与演示",
    ],
]

VALIDATION_ROWS = [
    [
        "全量客户端回归",
        "cargo test -p ylong_http_client --features full",
        "已通过",
        "覆盖单元测试、集成测试与文档测试",
    ],
    [
        "异步 HTTPS 代理",
        "ylong_http_client/tests/sdv_async_https_proxy.rs",
        "已通过",
        "验证 HTTPS 代理隧道与双向 TLS 场景",
    ],
    [
        "同步 HTTPS 代理",
        "ylong_http_client/tests/sdv_sync_https_proxy.rs",
        "已通过",
        "验证同步链路的 HTTPS 代理与双向 TLS",
    ],
    [
        "示例代码",
        "ylong_http_client/examples/async_proxy_https.rs\nylong_http_client/examples/sync_proxy_https.rs",
        "已补齐",
        "可直接作为比赛演示或用户入门参考",
    ],
    [
        "文档入口",
        "README.md\ndocs/user_guide.md\nylong_http_client/src/lib.rs",
        "已补齐",
        "公开接口、配置边界与使用方式都有对应说明",
    ],
]

VALUE_POINTS = [
    "功能完整：支持独立 HTTPS 代理配置入口，同时支持代理链路和目标链路的 TLS / mTLS。",
    "工程闭环：公开 API、连接器、OpenSSL 适配、连接池、测试、示例和文档同步落地。",
    "可维护：代理 TLS 配置与目标 TLS 配置边界清晰，便于后续继续扩展认证方式、策略控制与性能优化。",
    "可展示：现有示例、测试与文档可以直接支撑 5 分钟作品展示视频录制。",
]

SUBMISSION_POINTS = [
    "源代码、方案文档和 5 分钟内作品展示视频需要统一托管到 GitLink 平台并开源。",
    "比赛提交前需要补充第三方依赖引用清单，并完成“第三方代码占比不超过 30%”的人工自检与说明。",
    "建议在仓库中增加一页提交说明，写清运行环境、构建命令、测试命令、演示路径和开源协议。",
]


def set_run_font(run, size, *, bold=False, color="000000"):
    run.font.name = "Calibri"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def style_paragraph(paragraph, *, before=0, after=8, line_spacing=1.25):
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = line_spacing


def add_heading(doc, text, *, level=1):
    p = doc.add_paragraph()
    style_paragraph(
        p,
        before=18 if level == 1 else 12,
        after=8 if level == 1 else 6,
        line_spacing=1.2,
    )
    run = p.add_run(text)
    if level == 1:
        set_run_font(run, 16, bold=True, color="2E74B5")
    else:
        set_run_font(run, 13, bold=True, color="2E74B5")


def add_body(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    style_paragraph(p, after=8, line_spacing=1.33)
    set_run_font(p.add_run(text), 11)


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    style_paragraph(p, after=4, line_spacing=1.2)
    set_run_font(p.add_run(text), 10.5)


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def build_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"

    for idx, header in enumerate(headers):
        cell = table.rows[0].cells[idx]
        cell.width = Inches(widths[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "EDEDED")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        style_paragraph(p, after=4, line_spacing=1.15)
        set_run_font(p.add_run(header), 10, bold=True)

    for row in rows:
        tr = table.add_row()
        for idx, value in enumerate(row):
            cell = tr.cells[idx]
            cell.width = Inches(widths[idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            style_paragraph(p, after=4, line_spacing=1.15)
            set_run_font(p.add_run(value), 9.5)

    return table


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_paragraph(title, after=6, line_spacing=1.2)
    set_run_font(title.add_run(TITLE), 20, bold=True, color="1F3A5F")

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_paragraph(subtitle, after=16, line_spacing=1.15)
    set_run_font(subtitle.add_run(SUBTITLE), 11, color="555555")

    add_heading(doc, "1. 项目概述")
    for text in INTRO:
        add_body(doc, text)

    add_heading(doc, "2. 问题定义")
    for text in PROBLEMS:
        add_bullet(doc, text)

    add_heading(doc, "3. 设计原则与方案边界")
    for text in DESIGN:
        add_body(doc, text)

    add_heading(doc, "4. 代码实现与关键落点")
    add_body(doc, "本次改造覆盖公开接口、连接器、TLS 适配、连接复用与外部可用性，关键落点如下表所示。")
    build_table(
        doc,
        ["层面", "新增 / 调整", "关键文件", "结果"],
        IMPLEMENTATION_ROWS,
        [1.15, 1.45, 2.2, 1.7],
    )

    add_heading(doc, "5. 测试与验证")
    add_body(doc, "实现完成后，已针对公开入口、异步与同步 HTTPS 代理场景、示例与文档进行验证，结果如下。")
    build_table(
        doc,
        ["验证项", "命令 / 文件", "状态", "说明"],
        VALIDATION_ROWS,
        [1.2, 2.0, 0.9, 1.9],
    )

    add_heading(doc, "6. 作品价值")
    for text in VALUE_POINTS:
        add_bullet(doc, text)

    add_heading(doc, "7. 提交材料与合规说明")
    for text in SUBMISSION_POINTS:
        add_bullet(doc, text)

    add_heading(doc, "8. 结论")
    add_body(
        doc,
        "基于真实仓库的实现状态，ylong_http_client 已经具备作为比赛作品核心功能进行展示与提交的条件。后续工作重点不再是补核心能力，而是补齐 GitLink 开源仓库整理、展示视频录制、第三方引用清单和最终提交打包。",
    )

    doc.save(OUTPUT)
    print(str(OUTPUT))


if __name__ == "__main__":
    main()
