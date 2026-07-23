import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('C:/project/DeskNotes/Public/frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the duplicate section - it's between the first login-remember closing tag
# and the login button. The duplicate starts at the second captchaField.
dup_marker = '</div>\n    <div class="login-field" id="captchaField" style="display:none">\n      <label>验证码</label>\n      <div style="display:flex;gap:8px;align-items:center">\n        <input id="loginCaptcha"'
btn_marker = '<button class="login-btn" id="loginBtn" onclick="doLogin()">'

# Find all occurrences
first_occurrence = content.find(dup_marker)
second_occurrence = content.find(dup_marker, first_occurrence + 1)
btn_pos = content.find(btn_marker)

print(f"First occurrence of dup: {first_occurrence}")
print(f"Second occurrence of dup: {second_occurrence}")
print(f"Button position: {btn_pos}")

if second_occurrence > 0 and btn_pos > second_occurrence:
    # Remove from second occurrence to just before the button
    before = content[:second_occurrence]
    # Find where the second block ends (just before the button)
    after = content[btn_pos:]
    new_content = before + after
    print(f"Removed {btn_pos - second_occurrence} bytes of duplicate content")
    
    with open('C:/project/DeskNotes/Public/frontend/index.html', 'w', encoding='utf-8') as f:
        f.write(new_content)
    print(f"File size: {len(content)} -> {len(new_content)} bytes")
else:
    print(f"Could not find duplicates: first={first_occurrence} second={second_occurrence} btn={btn_pos}")
