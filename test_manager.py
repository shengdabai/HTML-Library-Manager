import http.client
import urllib.parse
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from manager import Catalog, create_server


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='html-manager-runtime-')
        self.directory = Path(self.temp.name).resolve()
        self.sources = self.directory / 'sources'
        self.sources.mkdir()
        self.html = self.sources / '报告 #1.html'
        self.html.write_text('<title>核心需求研究</title><h1>重点内容</h1><p>全文独有词 searchable</p>')
        self.catalog = Catalog(self.directory / 'state', [self.sources])
        self.catalog.refresh(asynchronous=False)
        self.server = create_server(self.catalog, 0)
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def request(self, method, url, value=None, headers=None):
        base = {'Host': f'127.0.0.1:{self.port}'}
        if method == 'POST':
            base.update({'Origin': f'http://127.0.0.1:{self.port}',
                         'X-HTML-Token': self.catalog.token, 'Content-Type': 'application/json'})
        base.update(headers or {})
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        connection.request(method, url, body=json.dumps(value).encode() if value is not None else None, headers=base)
        response = connection.getresponse()
        status, body = response.status, response.read()
        connection.close()
        return status, json.loads(body)

    def identifier(self):
        return next(iter(self.catalog.records))

    def test_search_fulltext_unicode_and_no_source_serving(self):
        code, payload = self.request('GET', '/api/library?q=searchable')
        self.assertEqual(code, 200)
        self.assertEqual(payload['total'], 1)
        self.assertNotIn('text', payload['records'][0])
        self.assertEqual(self.request('GET', '/api/library?q=absent')[1]['total'], 0)
        self.assertEqual(self.request('GET', '/etc/passwd')[0], 404)
        self.assertEqual(self.request('GET', '/api/library?offset=oops')[0], 400)

    def test_host_origin_token_and_cross_site_enforcement(self):
        self.assertEqual(self.request('GET', '/api/library', headers={'Host': 'evil.example'})[0], 403)
        self.assertEqual(self.request('GET', '/api/library', headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.request('GET', '/api/library', headers={'Sec-Fetch-Site': 'cross-site'})[0], 403)
        for headers in [{'X-HTML-Token': ''}, {'Origin': 'null'}, {'Content-Type': 'text/plain'}]:
            self.assertEqual(self.request('POST', '/api/open', {'id': self.identifier()}, headers)[0], 403)

    def test_malformed_request_url_returns_json_error(self):
        status, payload = self.request('GET', 'http://[invalid')
        self.assertEqual(status, 400)
        self.assertIn('error', payload)
        self.assertEqual(self.request('GET', '/api/library')[0], 200)

    def test_favorites_survive_restart(self):
        code, _ = self.request('POST', '/api/favorite', {'id': self.identifier()})
        self.assertEqual(code, 200)
        payload = self.request('GET', '/api/library?scope=favorites')[1]
        self.assertEqual(payload['total'], 1)
        again = Catalog(self.directory / 'state', [self.sources])
        self.assertEqual(again.view({'scope': ['favorites']})['total'], 1)

    def test_open_is_indexed_argument_array_and_tracks_history(self):
        with patch('manager.sys.platform', 'darwin'), patch('manager.subprocess.run') as run:
            self.assertEqual(self.request('POST', '/api/open', {'id': self.identifier()})[0], 200)
            self.assertEqual(run.call_args.args[0], ['/usr/bin/open', str(self.html)])
        self.assertEqual(self.request('GET', '/api/library?scope=recent')[1]['total'], 1)
        self.assertEqual(self.request('POST', '/api/open', {'id': str(self.html)})[0], 400)

    def test_open_target_cross_platform(self):
        from manager import open_target
        with patch('manager.sys.platform', 'darwin'), patch('manager.subprocess.run') as run:
            open_target('/tmp/demo.html')
            self.assertEqual(run.call_args.args[0], ['/usr/bin/open', '/tmp/demo.html'])
        with patch('manager.sys.platform', 'linux'), patch('manager.shutil.which', return_value='/usr/bin/xdg-open'), patch('manager.subprocess.run') as run:
            open_target('/tmp/demo.html')
            self.assertEqual(run.call_args.args[0], ['/usr/bin/xdg-open', '/tmp/demo.html'])
        with patch('manager.sys.platform', 'win32'), patch.object(os, 'startfile', create=True) as startfile:
            open_target('C:\\demo.html')
            startfile.assert_called_once_with('C:\\demo.html')

    def test_missing_and_replaced_symlink_refused(self):
        identifier = self.identifier()
        self.html.unlink()
        with patch('manager.subprocess.run') as run:
            self.assertEqual(self.request('POST', '/api/open', {'id': identifier})[0], 400)
            run.assert_not_called()
        target = self.directory / 'somewhere.html'
        target.write_text('<title>存在的符号链接目标</title>')
        self.html.symlink_to(target)
        with patch('manager.subprocess.run') as run:
            self.assertEqual(self.request('POST', '/api/open', {'id': identifier})[0], 400)
            run.assert_not_called()

    def test_refresh_added_changed_removed_files(self):
        self.html.write_text('<title>修改后的主题</title>')
        other = self.sources / 'new.htm'
        other.write_text('<title>新增页面</title>')
        self.catalog.refresh(asynchronous=False)
        self.assertEqual(len(self.catalog.records), 2)
        self.assertIn('修改后的主题', [r['title'] for r in self.catalog.records.values()])
        self.html.unlink()
        self.catalog.refresh(asynchronous=False)
        self.assertEqual(len(self.catalog.records), 1)

    def test_bad_request_and_sources_cannot_target_system_or_private_dirs(self):
        self.assertEqual(self.request('POST', '/api/roots', {'roots': ['/etc']})[0], 400)
        self.assertEqual(self.request('POST', '/api/roots', {'roots': []})[0], 400)
        self.assertEqual(self.request('POST', '/api/open', [self.identifier()])[0], 400)
        self.assertEqual(self.request('POST', '/api/open', {'id': {}})[0], 400)

    def test_removed_source_never_retained_by_uncertain_scan_or_restart(self):
        other = self.directory / 'other'
        other.mkdir()
        new = Catalog(self.directory / 'state', [other])
        self.assertEqual(len(new.records), 0)
        with patch('manager.discover', return_value=([], {'limited': True, 'issue_count': 1})):
            new.refresh(asynchronous=False)
        self.assertEqual(len(new.records), 0)
        self.assertEqual(len(Catalog(self.directory / 'state', [other]).records), 0)

    def test_theme_filter_uses_first_subfolder_and_lists_counts(self):
        themed = self.sources / '01-主题A' / '子目录'
        themed.mkdir(parents=True)
        (themed / 'a.html').write_text('<title>主题A页面</title>')
        (self.sources / '02-主题B').mkdir()
        (self.sources / '02-主题B' / 'b.html').write_text('<title>主题B页面</title>')
        self.catalog.refresh(asynchronous=False)
        payload = self.request('GET', '/api/library')[1]
        root = str(self.sources)
        self.assertEqual(payload['themes'], [{'root': root, 'name': '01-主题A', 'count': 1}, {'root': root, 'name': '02-主题B', 'count': 1}])
        code, payload = self.request('GET', '/api/library?theme=01-%E4%B8%BB%E9%A2%98A')
        self.assertEqual([r['title'] for r in payload['records']], ['主题A页面'])
        self.assertEqual(self.request('GET', '/api/library?theme=01-%E4%B8%BB%E9%A2%98A&theme_root=/nowhere')[1]['total'], 0)
        code, payload = self.request('GET', '/api/library?theme=01-%E4%B8%BB%E9%A2%98A&theme_root=' + urllib.parse.quote(root))
        self.assertEqual(code, 200)
        self.assertEqual([r['title'] for r in payload['records']], ['主题A页面'])
        self.assertEqual(self.request('GET', '/api/library?theme=missing')[1]['total'], 0)
        self.assertEqual(self.request('GET', '/api/library')[1]['total'], 3)

    def test_export_refuses_existing_unless_force_then_replaces_atomically(self):
        import manager
        out = self.directory / 'catalog.html'
        argv = ['manager.py', 'export', '--root', str(self.sources), '--out', str(out), '--state-dir', str(self.directory / 'export-state')]
        def run(*extra):
            with patch('manager.sys.argv', argv + list(extra)), patch('manager.validate_root', lambda value: Path(value)):
                manager.main()
        run()
        first = out.read_text()
        with self.assertRaises(FileExistsError):
            run()
        self.assertEqual(out.read_text(), first)
        (self.sources / 'later.html').write_text('<title>强制覆盖后新增</title>')
        run('--force')
        self.assertIn('强制覆盖后新增', out.read_text())
        self.assertEqual(oct(out.stat().st_mode & 0o777), '0o600')
        self.assertEqual([p.name for p in self.directory.iterdir() if p.name.startswith('.catalog.html')], [])

    def test_force_export_keeps_old_file_when_replace_or_write_fails(self):
        import manager
        out = self.directory / 'catalog.html'
        argv = ['manager.py', 'export', '--root', str(self.sources), '--out', str(out), '--state-dir', str(self.directory / 'export-state'), '--force']
        real_replace, real_fsync = os.replace, os.fsync
        def failing_replace(src, dst):  # Only the final swap into --out fails; scan-side atomic_json keeps working.
            if Path(dst) == out:
                raise OSError('replace blocked')
            return real_replace(src, dst)
        def failing_fsync(fd):  # Only the export temp file (sibling of --out, named .catalog.html.*.tmp) fails.
            name = ''
            try:
                import fcntl
                if hasattr(fcntl, 'F_GETPATH'):
                    name = fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(b'\0').decode()
            except OSError:
                pass
            if not name and Path(f'/proc/self/fd/{fd}').exists():
                name = os.readlink(f'/proc/self/fd/{fd}')
            if name and Path(name).parent == out.parent and Path(name).name.startswith('.' + out.name + '.'):
                raise OSError('disk full')
            return real_fsync(fd)
        def run(**patches):
            with patch('manager.sys.argv', argv), patch('manager.validate_root', lambda value: Path(value)):
                if patches:
                    with patch.multiple('manager.os', **patches):
                        manager.main()
                else:
                    manager.main()
        run()
        first = out.read_text()
        (self.sources / 'later.html').write_text('<title>替换失败不应出现</title>')
        with self.assertRaises(OSError):
            run(replace=failing_replace)
        self.assertEqual(out.read_text(), first)
        self.assertEqual([p.name for p in self.directory.iterdir() if p.name.startswith('.catalog.html')], [])
        with self.assertRaises(OSError):
            run(fsync=failing_fsync)
        self.assertEqual(out.read_text(), first)
        self.assertEqual([p.name for p in self.directory.iterdir() if p.name.startswith('.catalog.html')], [])

    def test_same_theme_name_under_two_roots_counted_and_filtered_per_root(self):
        other = self.directory / 'other'
        (other / '01-共同主题').mkdir(parents=True)
        (other / '01-共同主题' / 'o.html').write_text('<title>另一根目录页面</title>')
        (self.sources / '01-共同主题').mkdir()
        (self.sources / '01-共同主题' / 's.html').write_text('<title>主根目录页面</title>')
        catalog = Catalog(self.directory / 'state-two', [self.sources, other])
        catalog.refresh(asynchronous=False)
        payload = catalog.view({})
        self.assertEqual(payload['themes'], [{'root': str(self.sources), 'name': '01-共同主题', 'count': 1}, {'root': str(other), 'name': '01-共同主题', 'count': 1}])
        self.assertEqual([r['title'] for r in catalog.view({'theme': ['01-共同主题']})['records']], ['主根目录页面', '另一根目录页面'])
        self.assertEqual([r['title'] for r in catalog.view({'theme': ['01-共同主题'], 'theme_root': [str(other)]})['records']], ['另一根目录页面'])
        (other / '01-共同主题' / 'o.html').unlink()
        catalog.refresh(asynchronous=False)
        self.assertEqual(catalog.view({})['themes'], [{'root': str(self.sources), 'name': '01-共同主题', 'count': 1}])
        self.assertEqual(catalog.view({'theme': ['01-共同主题'], 'theme_root': [str(other)]})['total'], 0)

    def test_malformed_cache_and_state_recovers(self):
        state = self.directory / 'state'
        (state / 'catalog.json').write_text('{"records":[{"id":"bad"}]}')
        (state / 'state.json').write_text('{"favorites":{},"recent":[]}')
        new = Catalog(state, [self.sources])
        self.assertEqual(new.view({})['count'], 0)
        new.refresh(asynchronous=False)
        self.assertEqual(new.view({})['count'], 1)

    def test_nonfinite_cached_numbers_do_not_break_json_responses(self):
        sample = next(iter(self.catalog.records.values()))
        rows = [sample, dict(sample, id='bad-number', modified=float('nan'))]
        state = self.catalog.state_dir
        (state / 'catalog.json').write_text(json.dumps({'records': rows, 'report': {'elapsed': float('inf')}}))
        (state / 'state.json').write_text(json.dumps({'favorites': [], 'recent': {sample['id']: float('-inf')}}))
        restored = Catalog(state, [self.sources])
        payload = restored.view({})
        self.assertEqual(payload['total'], 1)
        self.assertEqual(payload['recent_count'], 0)
        json.dumps(payload, allow_nan=False)

    def test_excluded_cached_records_are_removed_on_restart_and_partial_scan(self):
        from library import extract
        excluded = []
        for directory in ['node_modules.nosync', 'build', 'Example.app']:
            folder = self.sources / directory
            folder.mkdir()
            page = folder / 'excluded.html'
            page.write_text('<title>不应被搜索的缓存</title>')
            excluded.append(dict(extract(page), root=str(self.sources), folder=directory))
        state = self.catalog.state_dir
        (state / 'catalog.json').write_text(json.dumps({'records': excluded, 'report': {}}))
        restarted = Catalog(state, [self.sources])
        self.assertEqual(restarted.view({})['total'], 0)
        self.catalog.records.update({r['id']: r for r in excluded})
        with patch('manager.discover', return_value=([], {'limited': True, 'issue_count': 1})):
            self.catalog.refresh(asynchronous=False)
        self.assertEqual([r['filename'] for r in self.catalog.view({})['records']], [self.html.name])

    def test_invalid_config_root_shapes_fall_back_to_defaults(self):
        from manager import default_roots
        for roots in [None, 'sources', [None], [7], [True], {}, [], [''], ['\x00'], ['relative'], ['~unknown-user']]:
            with self.subTest(roots=roots):
                (self.catalog.state_dir / 'config.json').write_text(json.dumps({'roots': roots}))
                restored = Catalog(self.catalog.state_dir)
                self.assertEqual(restored.roots, default_roots())

    def test_cached_sensitive_hidden_and_symlink_paths_are_not_searchable(self):
        sample = next(iter(self.catalog.records.values()))
        hidden = self.sources / '.hidden.html'
        sensitive = self.sources / 'credentials.fixture.html'
        linked = self.sources / 'linked.html'
        hidden.write_text('synthetic hidden fixture')
        sensitive.write_text('synthetic sensitive fixture')
        linked.symlink_to(self.html)
        rows = [dict(sample, id=str(number), path=str(path))
                for number, path in enumerate([hidden, sensitive, linked])]
        state = self.catalog.state_dir
        (state / 'catalog.json').write_text(json.dumps({'records': rows, 'report': {}}))
        restored = Catalog(state, [self.sources])
        self.assertEqual(restored.view({})['total'], 0)
        self.assertEqual(restored.records, {})

    def test_explicit_root_inside_normally_skipped_directory_remains_supported(self):
        from library import extract
        root = self.sources / 'build'
        root.mkdir()
        page = root / 'owner.html'
        page.write_text('<title>显式选择的资料目录</title>')
        row = dict(extract(page), root=str(root), folder='.')
        (self.catalog.state_dir / 'catalog.json').write_text(json.dumps({'records': [row], 'report': {}}))
        restored = Catalog(self.catalog.state_dir, [root])
        self.assertEqual(restored.view({})['total'], 1)
        restored.refresh(asynchronous=False)
        self.assertEqual(restored.view({})['total'], 1)

    def test_nested_explicit_roots_have_separate_root_allowances(self):
        home = self.directory / 'home'
        study = home / 'Desktop/study'
        projects = home / 'Desktop/projects'
        study.mkdir(parents=True)
        projects.mkdir(parents=True)
        (study / 'study.html').write_text('<title>学习笔记</title>')
        (projects / 'project.html').write_text('<title>项目文档</title>')
        env_roots = os.pathsep.join([str(home / 'Desktop'), str(projects)])
        with patch.dict(os.environ, {'HTML_MANAGER_ROOTS': env_roots}), patch('manager.Path.home', return_value=home):
            new = Catalog(self.directory / 'partition-state')
            self.assertEqual(new.roots, [home / 'Desktop', projects])
            new.refresh(asynchronous=False)
        self.assertEqual(len(new.records), 2)
        roots = {r['filename']: r['root'] for r in new.records.values()}
        self.assertEqual(roots['study.html'], str(home / 'Desktop'))
        self.assertEqual(roots['project.html'], str(projects))

    def test_default_roots_are_generic_and_honor_env_override(self):
        from manager import default_roots
        home = self.directory / 'home'
        with patch.dict(os.environ, {'HTML_MANAGER_ROOTS': ''}), patch('manager.Path.home', return_value=home):
            self.assertEqual(default_roots(), [home / 'Documents', home / 'Downloads', home / 'Desktop'])
        custom = os.pathsep.join([str(self.sources), str(self.directory)])
        with patch.dict(os.environ, {'HTML_MANAGER_ROOTS': custom}):
            self.assertEqual(default_roots(), [self.sources, self.directory])

    def test_content_type_charset_and_nonfinite_json_rejected(self):
        status, _ = self.request(
            'POST',
            '/api/favorite',
            {'id': self.identifier()},
            headers={'Content-Type': 'application/json; charset=utf-8'},
        )
        self.assertEqual(status, 200)
        for bad_raw in [b'{"id": NaN}', b'{"id": Infinity}', b'{"id": -Infinity}']:
            conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
            conn.request(
                'POST',
                '/api/favorite',
                body=bad_raw,
                headers={
                    'Host': f'127.0.0.1:{self.port}',
                    'Origin': f'http://127.0.0.1:{self.port}',
                    'X-HTML-Token': self.catalog.token,
                    'Content-Type': 'application/json; charset=utf-8',
                },
            )
            resp = conn.getresponse()
            resp.read()
            conn.close()
            self.assertEqual(resp.status, 400, bad_raw)

    def test_csp_uses_per_request_cryptographic_nonce_without_unsafe_inline(self):
        import re
        nonces = set()
        for path in ('/', '/', '/edit?id=' + self.identifier(), '/edit?id=' + self.identifier()):
            conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
            conn.request('GET', path, headers={'Host': f'127.0.0.1:{self.port}'})
            resp = conn.getresponse()
            body = resp.read().decode('utf-8')
            csp = resp.getheader('Content-Security-Policy') or ''
            conn.close()
            self.assertEqual(resp.status, 200)
            match = re.search(r"script-src 'nonce-([A-Za-z0-9_-]+)'", csp)
            self.assertIsNotNone(match, csp)
            self.assertNotIn("script-src 'unsafe-inline'", csp)
            nonce = match.group(1)
            self.assertIn(f'<script nonce="{nonce}">', body)
            nonces.add(nonce)
        self.assertEqual(len(nonces), 4)

    def test_shareable_export_strips_local_paths_and_file_uris(self):
        import manager
        out = self.directory / 'shareable.html'
        argv = ['manager.py', 'export', '--root', str(self.sources), '--out', str(out),
                '--state-dir', str(self.directory / 'share-state'), '--shareable']
        with patch('manager.sys.argv', argv):
            manager.main()
        content = out.read_text(encoding='utf-8')
        self.assertNotIn('file://', content)
        self.assertNotIn(str(self.sources), content)
        self.assertNotIn('nonce="__NONCE__"', content)
        self.assertIn('核心需求研究', content)

    def test_post_rejects_byok_fields_and_deep_nesting(self):
        for field in ('apiKey', 'baseUrl', 'proxyUrl', 'customUrl', 'endpoint',
                      'api_host', 'claude_api_token', 'llm_endpoint', 'api_secret',
                      'aiEndpoint', 'llmBase', 'openaiApiKey2', 'proxy_url'):
            status, payload = self.request('POST', '/api/favorite', {'id': self.identifier(), field: 'https://evil.example'})
            self.assertEqual(status, 422, (field, payload))
        for secret in ('sk-proj-abc1234567890', 'sk-ant-api03-abcdef1234', 'sk-1234567890abcdef',
                       'AIzaSyDaB1c2D3e4F5g6H7i8J9k0', 'gho_1234567890abcdef', 'github_pat_11ABCDEF1234567890'):
            status, payload = self.request('POST', '/api/favorite', {'id': self.identifier(), 'note': secret})
            self.assertEqual(status, 422, (secret, payload))
        nested = {'id': self.identifier()}
        cur = nested
        for _ in range(11):
            cur['child'] = {}
            cur = cur['child']
        status, payload = self.request('POST', '/api/favorite', nested)
        self.assertEqual(status, 422, payload)


if __name__ == '__main__':
    unittest.main()
