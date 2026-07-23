import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'rb') as f:
    content = f.read()

# Fix doLogout
old_logout = b'// ==================== LOGOUT ====================\nlet _loggedOut = false;  // prevent auto-login after logout\nasync function doLogout() {\n  _loggedOut = true;\n  try {\n    await window.pywebview.api.remote_logout();\n    document.getElementById(\'loginScreen\').style.display = \'flex\';\n    document.getElementById(\'loginPassword\').value = \'\';\n    document.getElementById(\'loginUsername\').value = \'\';\n    document.getElementById(\'loginUsername\').focus();\n    document.getElementById(\'loginError\').textContent = \'\';\n    document.getElementById(\'loginError\').classList.remove(\'show\');\n    showToast(\'\xe5\xb7\xb2\xe9\x80\x80\xe5\x87\xba\xe7\x99\xbb\xe5\xbd\x95\');\n  } catch(e) {\n    showToast(\'\xe9\x80\x80\xe5\x87\xba\xe7\x99\xbb\xe5\xbd\x95\xe5\xa4\xb1\xe8\xb4\xa5\');\n  }\n  setTimeout(function() { _loggedOut = false; }, 500);\n}'

new_logout = b'// ==================== LOGOUT ====================\nlet _loggedOut = 0;\nasync function doLogout() {\n  _loggedOut = Date.now();\n  try {\n    await window.pywebview.api.remote_logout();\n    document.getElementById(\'loginScreen\').style.display = \'flex\';\n    document.getElementById(\'loginPassword\').value = \'\';\n    document.getElementById(\'loginUsername\').value = \'\';\n    document.getElementById(\'loginUsername\').focus();\n    document.getElementById(\'loginError\').textContent = \'\';\n    document.getElementById(\'loginError\').classList.remove(\'show\');\n    showToast(\'\xe5\xb7\xb2\xe9\x80\x80\xe5\x87\xba\xe7\x99\xbb\xe5\xbd\x95\');\n  } catch(e) {\n    showToast(\'\xe9\x80\x80\xe5\x87\xba\xe7\x99\xbb\xe5\xbd\x95\xe5\xa4\xb1\xe8\xb4\xa5\');\n  }\n}'

if old_logout in content:
    content = content.replace(old_logout, new_logout)
    print('doLogout fixed')
else:
    print('doLogout pattern NOT found!')
    # Show what's near
    idx = content.find(b'async function doLogout')
    if idx >= 0:
        end = content.find(b'\n}\n', idx) + 3
        print('Found:', content[idx:end])
    else:
        print('doLogout function not found at all')

# Fix doLogin guard
old_login_guard = b'if (_loggedOut) { _loggedOut = false; return; }'
new_login_guard = b'if (_loggedOut && Date.now() - _loggedOut < 3000) { return; }'

if old_login_guard in content:
    content = content.replace(old_login_guard, new_login_guard)
    print('doLogin guard fixed')
else:
    print('doLogin guard NOT found!')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'wb') as f:
    f.write(content)

print('File written:', len(content), 'bytes')
