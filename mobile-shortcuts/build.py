"""Read-only metadata export and generic native Apple Shortcuts builder."""
from __future__ import annotations

import argparse
import json
import os
import plistlib
import re
import uuid
from pathlib import Path

BASE = Path(__file__).parent
DEFAULT_QUERIES = ['指南', '笔记', '设计', '方法', '参考']


def token(u: str, name: str = 'Text') -> dict:
    return {
        'WFSerializationType': 'WFTextTokenAttachment',
        'Value': {'Type': 'ActionOutput', 'OutputUUID': u, 'OutputName': name},
    }


def texttoken(prefix: str, u: str, suffix: str = '') -> dict:
    return {
        'WFSerializationType': 'WFTextTokenString',
        'Value': {
            'string': prefix + '\ufffc' + suffix,
            'attachmentsByRange': {
                '{%d, 1}' % (len(prefix.encode('utf-16-le')) // 2): token(u)['Value'],
            },
        },
    }


def workflow(test: bool = False) -> dict:
    acts = []

    def add(action_id: str, **params) -> str:
        u = str(uuid.uuid4()).upper()
        params['UUID'] = u
        acts.append({
            'WFWorkflowActionIdentifier': 'is.workflow.actions.' + action_id,
            'WFWorkflowActionParameters': params,
        })
        return u

    if test:
        f = add('gettext', WFTextActionText='普通记录\t介绍\ta.html\n测试[AI].*中文\t介绍\t中文 空格.html\n其他记录\t介绍\tc.html')
        query = add('gettext', WFTextActionText='[AI].*')
    else:
        add(
            'comment',
            WFCommentActionText=(
                '只读搜索：请选择您的本地 HTML 资料目录，再输入一个关键词。'
                '目录内须包含 资料搜索索引.txt。仅搜索标题、摘要和文件名，不会修改原文件。'
            ),
        )
        folder = add('file.select', WFPickingMode='Folders', SelectMultiple=False)
        f = add(
            'documentpicker.open',
            WFFile=token(folder),
            WFGetFilePath='资料搜索索引.txt',
            WFFileErrorIfNotFound=True,
            WFGetFolderContents=False,
        )
        f = add('detect.text', WFInput=token(f))
        query = add(
            'ask',
            WFAskActionPrompt='输入一个关键词（标题 / 摘要 / 文件名）',
            WFInputType='Text',
            WFAllowsMultilineText=False,
        )
    escaped = add(
        'text.replace',
        WFInput=texttoken('', query),
        WFReplaceTextFind='\\E',
        WFReplaceTextReplace='\\E\\\\E\\Q',
        WFReplaceTextRegularExpression=False,
        WFReplaceTextCaseSensitive=True,
    )
    match = add(
        'text.match',
        text=texttoken('', f),
        WFMatchTextPattern=texttoken('(?im)^[^\\r\\n]*\\Q', escaped, '\\E[^\\r\\n]*$'),
        WFMatchTextCaseSensitive=False,
    )
    if test:
        add('gettext', WFTextActionText=texttoken('', match))
    else:
        g = str(uuid.uuid4()).upper()
        add(
            'conditional',
            WFControlFlowMode=0,
            GroupingIdentifier=g,
            WFCondition=101,
            WFInput={'Type': 'Variable', 'Variable': token(match)},
        )
        add('showresult', Text='没有匹配。请换一个关键词；当前搜索标题、摘要和文件名。')
        add('exit')
        add('conditional', WFControlFlowMode=2, GroupingIdentifier=g)
        choice = add(
            'choosefromlist',
            WFInput=token(match),
            WFChooseFromListActionPrompt='选择资料（标题 / 摘要 / 文件名）',
            WFChooseFromListActionSelectMultiple=False,
        )
        fields = add(
            'text.split',
            text=texttoken('', choice),
            WFTextSeparator='Custom',
            WFTextCustomSeparator='\t',
        )
        rel_path = add('getitemfromlist', WFInput=token(fields), WFItemSpecifier='Last Item')
        file_obj = add(
            'documentpicker.open',
            WFFile=token(folder),
            WFGetFilePath=texttoken('', rel_path),
            WFFileErrorIfNotFound=True,
            WFGetFolderContents=False,
        )
        add('previewdocument', WFInput=token(file_obj))
    return {
        'WFWorkflowMinimumClientVersion': 900,
        'WFWorkflowMinimumClientVersionString': '900',
        'WFWorkflowClientVersion': '3036.0.4',
        'WFWorkflowIcon': {'WFWorkflowIconStartColor': 4282601983, 'WFWorkflowIconGlyphNumber': 61440},
        'WFWorkflowActions': acts,
        'WFWorkflowInputContentItemClasses': ['WFStringContentItem', 'WFGenericFileContentItem'],
        'WFWorkflowTypes': [],
        'WFWorkflowImportQuestions': [],
        'WFQuickActionSurfaces': [],
        'WFWorkflowHasShortcutInputVariables': False,
        'WFWorkflowOutputContentItemClasses': [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='Generate a read-only TSV index and Apple Shortcut for a local HTML library.')
    parser.add_argument(
        '--root',
        type=Path,
        default=Path(os.environ.get('HTML_MANAGER_ROOT', Path.home() / 'Documents')).expanduser().absolute(),
        help='Local HTML library root directory (default: $HTML_MANAGER_ROOT or ~/Documents)',
    )
    parser.add_argument(
        '--catalog',
        type=Path,
        default=None,
        help='Exported static catalog HTML file (default: <root>/00-HTML资料库目录.html)',
    )
    parser.add_argument(
        '--out-dir',
        type=Path,
        default=BASE,
        help='Output directory for generated index and unsigned shortcut',
    )
    args = parser.parse_args()
    root = args.root.expanduser().absolute()
    catalog_path = (args.catalog or (root / '00-HTML资料库目录.html')).expanduser().absolute()
    out_dir = args.out_dir.expanduser().absolute()
    out_dir.mkdir(parents=True, exist_ok=True)

    html = catalog_path.read_text(encoding='utf-8')
    match = re.search(r'<script id="snapshot" type="application/json">(.*?)</script>', html, re.S)
    if not match:
        raise SystemExit('未在目录 HTML 中找到 snapshot 数据块')
    data = json.loads(match.group(1))
    clean = lambda s: re.sub(r'[\t\r\n]+', ' ', str(s or '')).strip()
    records = []
    for r in data.get('records', []):
        raw_path = r.get('path')
        if not raw_path:
            continue
        p = Path(raw_path)
        if p.is_relative_to(root) and p.exists() and p != catalog_path:
            records.append((clean(r.get('title')), clean(r.get('snippet'))[:160], str(p.relative_to(root))))
    lines = ['\t'.join(r) for r in records]
    (out_dir / '资料搜索索引.txt').write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8')

    pilot = []
    for q in DEFAULT_QUERIES:
        for row in records:
            if q.lower() in '\t'.join(row).lower() and row not in pilot:
                pilot.append(row)
                if sum(q.lower() in '\t'.join(x).lower() for x in pilot) >= 2:
                    break
    (out_dir / '试用索引.txt').write_text('\n'.join('\t'.join(r) for r in pilot) + ('\n' if pilot else ''), encoding='utf-8')
    (out_dir / 'HTML资料搜索.unsigned.shortcut').write_bytes(plistlib.dumps(workflow(False), fmt=plistlib.FMT_BINARY))
    print(json.dumps({
        'records': len(records),
        'pilot': len(pilot),
        'index_bytes': (out_dir / '资料搜索索引.txt').stat().st_size,
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
