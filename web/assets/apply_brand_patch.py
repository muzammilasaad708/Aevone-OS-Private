from pathlib import Path
import argparse, shutil, sys, datetime

DEFAULT = r'D:\Aevon OS System\clone\Aevone-OS-Private'
p = argparse.ArgumentParser(description='AEVONE OS safe frontend-only branding patch v2')
p.add_argument('project', nargs='?', default=DEFAULT)
p.add_argument('--check', action='store_true', help='Inspect without modifying files')
p.add_argument('--rollback', action='store_true', help='Restore original frontend files from v2 backup')
a = p.parse_args()
root = Path(a.project).resolve()
web = root/'web'
index, app, styles = (web/n for n in ('index.html','app.js','styles.css'))
backup = root/'brand-backup-v2'
source = Path(__file__).resolve().parent
logo, divider = (web/'assets'/n for n in ('aevone-logo.svg','aevone-divider.svg'))

if a.rollback:
    if not all((backup/n).is_file() for n in ('index.html','app.js','styles.css')):
        sys.exit('STOP: v2 backup missing. No changes made.')
    for f in (index,app,styles):
        shutil.copy2(backup/f.name,f)
    for n in ('brand.css','brand-intro.js'):
        f=web/n
        if f.exists(): f.unlink()
    print('ROLLBACK COMPLETE: original index.html, app.js and styles.css restored.')
    sys.exit(0)

required = [index,app,styles,logo,divider,source/'brand.css',source/'brand-intro.js']
missing = [str(f) for f in required if not f.is_file()]
if missing:
    print('STOP: Required files missing. Nothing modified:')
    for f in missing: print(' -',f)
    sys.exit(1)
html=index.read_text(encoding='utf-8')
code=app.read_text(encoding='utf-8')
if '<link rel="stylesheet" href="./styles.css">' not in html or '<script src="./config.js"></script>' not in html:
    sys.exit('STOP: Unexpected index.html structure. No changes made.')
if '<div class="brandicon">A<span>✦</span></div>' not in code and 'aevone-brand-logo' not in code:
    sys.exit('STOP: Expected brand placeholder not found. No changes made.')
if 'brand.css' in html or 'brand-intro.js' in html:
    sys.exit('STOP: A branding patch appears to be installed already. No changes made.')
if a.check:
    print('PREFLIGHT OK: expected frontend structure and both original SVG assets found. No files modified.')
    sys.exit(0)
if backup.exists():
    sys.exit('STOP: v2 backup already exists. No changes made. Inspect backup or rollback first.')
backup.mkdir()
for f in (index,app,styles): shutil.copy2(f,backup/f.name)
html=html.replace('<link rel="stylesheet" href="./styles.css">', '<link rel="stylesheet" href="./styles.css">\n  <link rel="stylesheet" href="./brand.css">\n  <link rel="preconnect" href="https://fonts.googleapis.com">\n  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700&display=swap" rel="stylesheet">',1)
html=html.replace("style-src 'self';", "style-src 'self' https://fonts.googleapis.com;",1)
html=html.replace("img-src 'self' data: https:;", "img-src 'self' data: https:; font-src 'self' https://fonts.gstatic.com;",1)
html=html.replace('<script src="./config.js"></script>', '<script src="./brand-intro.js"></script>\n  <script src="./config.js"></script>',1)
code=code.replace('<div class="brandicon">A<span>✦</span></div>', '<div class="brandicon"><img class="aevone-brand-logo" src="./assets/aevone-logo.svg" alt="AEVONE logo"></div>')
code=code.replace('<div class="monogram">A<span>✦</span></div>', '<div class="monogram"><img class="aevone-brand-logo" src="./assets/aevone-logo.svg" alt="AEVONE logo"></div>')
try:
    index.write_text(html,encoding='utf-8')
    app.write_text(code,encoding='utf-8')
    shutil.copy2(source/'brand.css',web/'brand.css')
    shutil.copy2(source/'brand-intro.js',web/'brand-intro.js')
except Exception:
    for f in (index,app,styles): shutil.copy2(backup/f.name,f)
    raise
print('SUCCESS: v2 frontend brand patch installed. Backup:',backup)
print('Test login, navigation, dashboard and Supabase before committing.')
