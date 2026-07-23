import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix doLogout - replace the reload version with proper logout
old = 'async function doLogout() {\n  try {\n    await window.pywebview.api.remote_logout();\n    // Reload page to reset all state cleanly\n    document.location.reload();\n  } catch(e) {\n    showToast(\'退出登录失败\');\n  }\n}'

new = 'async function doLogout() {\n  let ts = Date.now();\n  try {\n    await window.pywebview.api.remote_logout();\n    document.getElementById(\'loginScreen\').style.display = \'flex\';\n    document.getElementById(\'loginPassword\').value = \'\';\n    document.getElementById(\'loginUsername\').value = \'\';\n    document.getElementById(\'loginUsername\').focus();\n    document.getElementById(\'loginError\').textContent = \'\';\n    document.getElementById(\'loginError\').classList.remove(\'show\');\n    showToast(\'已退出登录\');\n    // Block auto-login for 3 seconds\n    let checkInterval = setInterval(function() {\n      if (Date.now() - ts > 3000) {\n        clearInterval(checkInterval);\n        return;\n      }\n      document.getElementById(\'loginBtn\').disabled = true;\n    }, 50);\n  } catch(e) {\n    showToast(\'退出登录失败\');\n  }\n}'

if old in content:
    content = content.replace(old, new)
    print('doLogout fixed successfully')
else:
    print('doLogout pattern NOT FOUND!')
    idx = content.find('async function doLogout()')
    if idx >= 0:
        end = content.find('\n}\n', idx)
        if end > 0:
            end = content.find('\n', end+1)
        print('Found:', repr(content[idx:end]))

with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done:', len(content), 'bytes')
