import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix doLogout - replace the entire function
old = '// ==================== LOGOUT ====================\nlet _loggedOut = false;  // prevent auto-login after logout\nasync function doLogout() {\n  _loggedOut = true;\n  try {\n    await window.pywebview.api.remote_logout();\n    document.getElementById(\'loginScreen\').style.display = \'flex\';\n    document.getElementById(\'loginPassword\').value = \'\';\n    document.getElementById(\'loginUsername\').value = \'\';\n    document.getElementById(\'loginUsername\').focus();\n    document.getElementById(\'loginError\').textContent = \'\';\n    document.getElementById(\'loginError\').classList.remove(\'show\');\n    showToast(\'已退出登录\');\n  } catch(e) {\n    showToast(\'退出登录失败\');\n  }\n  setTimeout(function() { _loggedOut = false; }, 500);\n}'

new = '// ==================== LOGOUT ====================\nlet _loggedOut = 0;\nasync function doLogout() {\n  _loggedOut = Date.now();\n  try {\n    await window.pywebview.api.remote_logout();\n    document.getElementById(\'loginScreen\').style.display = \'flex\';\n    document.getElementById(\'loginPassword\').value = \'\';\n    document.getElementById(\'loginUsername\').value = \'\';\n    document.getElementById(\'loginUsername\').focus();\n    document.getElementById(\'loginError\').textContent = \'\';\n    document.getElementById(\'loginError\').classList.remove(\'show\');\n    showToast(\'已退出登录\');\n  } catch(e) {\n    showToast(\'退出登录失败\');\n  }\n}'

if old in content:
    content = content.replace(old, new)
    print('doLogout fixed successfully')
else:
    print('doLogout pattern NOT FOUND!')
    # Try to show what's around
    idx = content.find('async function doLogout()')
    if idx >= 0:
        end = content.find('\n}\n', idx)
        if end > 0:
            end = content.find('\n', end+1) + 1
        print('Found:', repr(content[idx:idx+200]))
    else:
        print('doLogout function NOT FOUND!')

# Fix doLogin guard
old_guard = '  if (_loggedOut) { _loggedOut = false; return; }'
new_guard = '  if (_loggedOut && Date.now() - _loggedOut < 3000) { return; }'
if old_guard in content:
    content = content.replace(old_guard, new_guard)
    print('doLogin guard fixed')
else:
    print('doLogin guard NOT FOUND!')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done:', len(content), 'bytes')
