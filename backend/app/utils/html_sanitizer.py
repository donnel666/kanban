"""HTML 净化工具

基于 TipTap 富文本编辑器输出设计的白名单，防止 XSS 攻击。
"""

import re
from html.parser import HTMLParser
from io import StringIO


# TipTap 编辑器输出的标签白名单
ALLOWED_TAGS = {
    # 基础文本
    'p', 'br', 'span',
    # 标题
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    # 格式化
    'strong', 'b', 'em', 'i', 'u', 's', 'strike', 'del', 'mark', 'sub', 'sup',
    # 链接和图片
    'a', 'img',
    # 列表
    'ul', 'ol', 'li',
    # 引用和代码
    'blockquote', 'pre', 'code',
    # 表格
    'table', 'thead', 'tbody', 'tr', 'th', 'td',
    # 分割线
    'hr',
    # 任务列表（TipTap 特有）
    'input', 'label', 'div',
}

# 允许的属性白名单（按标签分类）
ALLOWED_ATTRS = {
    '*': ['class', 'style', 'data-type', 'data-checked'],  # 通用属性
    'a': ['href', 'target', 'rel', 'title'],
    'img': ['src', 'alt', 'title', 'width', 'height'],
    'td': ['colspan', 'rowspan', 'style'],
    'th': ['colspan', 'rowspan', 'style'],
    'input': ['type', 'checked', 'disabled'],
    'pre': ['class'],  # 代码块语言类
    'code': ['class'],
}

# 允许的 URL 协议
ALLOWED_PROTOCOLS = {'http', 'https', 'mailto', '/'}

# 允许的单个 style 声明模式（简化版，只允许安全的样式）
SAFE_STYLE_DECLARATION = re.compile(
    r'^('
    r'color:\s*#[0-9a-fA-F]{3,6}|'
    r'color:\s*rgb\(\d{1,3},\s*\d{1,3},\s*\d{1,3}\)|'
    r'background-color:\s*#[0-9a-fA-F]{3,6}|'
    r'background-color:\s*rgb\(\d{1,3},\s*\d{1,3},\s*\d{1,3}\)|'
    r'background:\s*#[0-9a-fA-F]{3,6}|'
    r'text-align:\s*(left|center|right|justify)|'
    r'text-decoration:\s*(underline|line-through|none)|'
    r'font-weight:\s*(bold|normal|\d{3})|'
    r'font-style:\s*(italic|normal)|'
    r'width:\s*\d+(%|px|em)|'
    r'height:\s*\d+(%|px|em)|'
    r'min-width:\s*\d+(%|px|em)'
    r')$',
    re.IGNORECASE
)


def is_safe_url(url: str) -> bool:
    """检查 URL 是否安全"""
    if not url:
        return False
    url = url.strip().lower()
    # 允许相对路径
    if url.startswith('/'):
        return True
    # 检查协议
    if ':' in url:
        protocol = url.split(':')[0]
        return protocol in ALLOWED_PROTOCOLS
    return True  # 无协议的相对路径


def sanitize_style(style: str) -> str:
    """净化 style 属性值"""
    if not style:
        return ''
    # 分割多个样式声明
    declarations = []
    for decl in style.split(';'):
        decl = decl.strip()
        if not decl:
            continue
        # 检查每个声明是否安全
        if SAFE_STYLE_DECLARATION.match(decl):
            declarations.append(decl)
    return '; '.join(declarations)


class HTMLSanitizer(HTMLParser):
    """HTML 净化解析器"""

    def __init__(self):
        super().__init__()
        self.output = StringIO()
        self.tag_stack = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag not in ALLOWED_TAGS:
            return

        self.tag_stack.append(tag)
        self.output.write(f'<{tag}')

        # 过滤属性
        allowed = set(ALLOWED_ATTRS.get('*', []))
        allowed.update(ALLOWED_ATTRS.get(tag, []))

        for name, value in attrs:
            name = name.lower()
            if name not in allowed:
                continue

            if value is None:
                self.output.write(f' {name}')
                continue

            # 特殊处理 href/src
            if name in ('href', 'src'):
                if not is_safe_url(value):
                    continue
                # 只允许我们的图片 API 或安全协议
                if name == 'src' and not (
                    value.startswith('/api/task-images/') or
                    value.startswith('data:image/') or
                    value.startswith('http://') or
                    value.startswith('https://')
                ):
                    continue

            # 特殊处理 style
            if name == 'style':
                value = sanitize_style(value)
                if not value:
                    continue

            # 转义属性值
            escaped = value.replace('&', '&amp;').replace('"', '&quot;')
            self.output.write(f' {name}="{escaped}"')

        self.output.write('>')

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag not in ALLOWED_TAGS:
            return
        if self.tag_stack and self.tag_stack[-1] == tag:
            self.tag_stack.pop()
        self.output.write(f'</{tag}>')

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag not in ALLOWED_TAGS:
            return

        self.output.write(f'<{tag}')

        allowed = set(ALLOWED_ATTRS.get('*', []))
        allowed.update(ALLOWED_ATTRS.get(tag, []))

        for name, value in attrs:
            name = name.lower()
            if name not in allowed:
                continue

            if value is None:
                self.output.write(f' {name}')
                continue

            if name in ('href', 'src'):
                if not is_safe_url(value):
                    continue
                if name == 'src' and not (
                    value.startswith('/api/task-images/') or
                    value.startswith('data:image/') or
                    value.startswith('http://') or
                    value.startswith('https://')
                ):
                    continue

            if name == 'style':
                value = sanitize_style(value)
                if not value:
                    continue

            escaped = value.replace('&', '&amp;').replace('"', '&quot;')
            self.output.write(f' {name}="{escaped}"')

        self.output.write(' />')

    def handle_data(self, data: str) -> None:
        # 转义文本内容
        escaped = data.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        self.output.write(escaped)

    def handle_entityref(self, name: str) -> None:
        # 保留实体引用
        self.output.write(f'&{name};')

    def handle_charref(self, name: str) -> None:
        # 保留字符引用
        self.output.write(f'&#{name};')

    def get_result(self) -> str:
        return self.output.getvalue()


def sanitize_html(html: str | None) -> str | None:
    """
    净化 HTML 内容，防止 XSS 攻击

    Args:
        html: 原始 HTML 字符串

    Returns:
        净化后的 HTML 字符串，如果输入为 None 则返回 None
    """
    if not html:
        return html

    try:
        sanitizer = HTMLSanitizer()
        sanitizer.feed(html)
        return sanitizer.get_result()
    except Exception:
        # 解析失败时返回转义后的纯文本
        return html.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
