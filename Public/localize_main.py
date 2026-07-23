import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Local/main.py', 'r', encoding='utf-8') as f:
    c = f.read()

# Remove cloud_config.json reading section
old = '''    # ─── Auto-connect via cloud_config.json (next to EXE) ───
    if not _server_url:
        try:
            _config_path = os.path.join(_exe_dir, "cloud_config.json")
            if os.path.exists(_config_path):
                import json as _json
                with open(_config_path, "r", encoding="utf-8") as _fc:
                    _cfg = _json.load(_fc)
                    _cfg_server = _cfg.get("server", "").strip()
                    if _cfg_server:
                        _server_url = _cfg_server
                        print(f"[DeskNotes] Auto-connecting from cloud_config.json: {_server_url}")
        except Exception as _e:
            print(f"[DeskNotes] cloud_config.json read error: {_e}")'''

# Find and replace this section
idx = c.find('Auto-connect via cloud_config.json')
if idx >= 0:
    start = c.find('    # ───', idx - 50)
    end = c.find('    _is_host', idx)
    if end < 0:
        end = c.find('\n\n', idx)
    block = c[start:end+1]
    # Replace with empty
    c = c.replace(block, '    ')
    print(f'Removed cloud_config section from {start} to {end}')
else:
    print('cloud_config section not found')

# Remove server startup (host mode) since local doesn't need embedded server
old_srv = '''    # ─── Host mode: auto-start server in background ───
    if _is_host:
        _port = _cli_args.port
        print(f"[DeskNotes] Starting server on port {_port}...")
        try:
            from server.main import run_server as _run_server
            import threading
            _srv_thread = threading.Thread(target=lambda: _run_server(port=_port), daemon=True)
            _srv_thread.start()
            time.sleep(1.5)
            _server_url = f"http://127.0.0.1:{_port}"
            print(f"[DeskNotes] Server ready, connecting client to {_server_url}")
        except Exception as _srv_err:
            print(f"[DeskNotes] Server startup failed: {_srv_err}")'''

if old_srv in c:
    c = c.replace(old_srv, '    # ─── Local mode: no server needed ───')
    print('Server startup removed')
else:
    print('Server startup pattern NOT found')

with open('C:/project/DeskNotes/Local/main.py', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Done: {len(c)} bytes')
