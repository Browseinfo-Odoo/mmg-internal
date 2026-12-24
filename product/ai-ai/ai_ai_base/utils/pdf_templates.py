# -*- coding: utf-8 -*-

DEFAULT_PRIMARY_COLOR = '#875a7b'
DEFAULT_SECONDARY_COLOR = '#dee2e6'

# Inline <style> block injected into the page content for custom styling
PDF_BODY_STYLE = """<style>
    h1 {{
        font-size: 22px;
        color: {primary_color};
        border-bottom: 2px solid {primary_color};
        padding-bottom: 8px;
        margin-bottom: 20px;
    }}
    h2 {{
        font-size: 17px;
        color: {primary_color};
        margin-top: 24px;
    }}
    h3 {{
        font-size: 14px;
        color: #555;
    }}
    table {{
        border-collapse: collapse;
        width: 100%;
        margin: 12px 0;
    }}
    th, td {{
        border: 1px solid #ddd;
        padding: 8px 10px;
        text-align: left;
    }}
    th {{
        background-color: {primary_color};
        color: #fff;
        font-weight: 600;
    }}
    tr:nth-child(even) {{
        background-color: {secondary_color};
    }}
    ul, ol {{
        margin: 8px 0;
        padding-left: 24px;
    }}
    p {{
        margin: 6px 0;
        line-height: 1.5;
    }}
</style>
"""
