import urllib.request
r = urllib.request.urlopen('http://127.0.0.1:8765/admin/', timeout=10)
html = r.read().decode('utf-8')
idx = html.find('onclick="adminLogin')
if idx < 0:
    print('ERROR: adminLogin onclick not found!')
else:
    print('adminLogin onclick found')
idx2 = html.find('adminPwdInput')
if idx2 < 0:
    print('ERROR: adminPwdInput not found!')
else:
    print('adminPwdInput found')
idx3 = html.find('function adminLogin')
if idx3 < 0:
    print('ERROR: adminLogin function not found!')
else:
    print('adminLogin function found')
print('Page OK')
