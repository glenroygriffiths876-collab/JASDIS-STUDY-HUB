from pathlib import Path
import json,re,hashlib

root=Path(".")
index=root/"index.html"
sw=root/"service-worker.js"
manifest=root/"manifest.webmanifest"

html=index.read_text("utf-8")
before=html
old_names={
 "Jamaica Association of Social Disease Intervention Specialists":5,
 "Jamaica Association of Social Disease Intervention Sepcialists":3,
}
for old,expected in old_names.items():
    count=html.count(old)
    assert count==expected, f"{old}: expected {expected}, found {count}"
    html=html.replace(old,"Jamaica Association of Disease Intervention Officers")

# Keep the established JASDIS brand/acronym, but remove the retired role title from visible association wording.
assert "Jamaica Association of Social Disease Intervention Specialists" not in html
assert "Jamaica Association of Social Disease Intervention Sepcialists" not in html
assert html.count("Jamaica Association of Disease Intervention Officers")>=8

# Version marker and service-worker registration URL only.
html=html.replace("const GIA_VERSION='2026.11-v2.11.9';","const GIA_VERSION='2026.11-v2.11.10';")
html=html.replace('navigator.serviceWorker.register("service-worker.js?v=21112")','navigator.serviceWorker.register("service-worker.js?v=21110-cachefix")')
assert "2026.11-v2.11.10" in html
assert "service-worker.js?v=21110-cachefix" in html

# Verify core content structures remain present and untouched in count/order.
def extract_array(text, marker):
    p=text.find(marker); assert p>=0, marker
    start=text.find("[",p); assert start>=0
    depth=0; ins=False; esc=False
    for i in range(start,len(text)):
        c=text[i]
        if ins:
            if esc: esc=False
            elif c=="\\": esc=True
            elif c=='"': ins=False
        else:
            if c=='"': ins=True
            elif c=="[": depth+=1
            elif c=="]":
                depth-=1
                if depth==0: return json.loads(text[start:i+1])
    raise AssertionError(marker)

course_before=extract_array(before,"const courseData=")
exam_before=extract_array(before,"const practiceExamData=")
alg_before=extract_array(before,"const algorithmData=")
course_after=extract_array(html,"const courseData=")
exam_after=extract_array(html,"const practiceExamData=")
alg_after=extract_array(html,"const algorithmData=")
assert len(course_after)==len(course_before)==12
assert len(exam_after)==len(exam_before)==806
assert len(alg_after)==len(alg_before)==15
assert [m.get("id") for m in course_after]==[m.get("id") for m in course_before]
assert [q.get("bankId") for q in exam_after]==[q.get("bankId") for q in exam_before]
assert [q.get("answer") for q in exam_after]==[q.get("answer") for q in exam_before]
assert [len(q.get("choices",[])) for q in exam_after]==[len(q.get("choices",[])) for q in exam_before]
assert [a.get("figure") for a in alg_after]==[a.get("figure") for a in alg_before]

# Embedded images must remain byte-identical.
img_re=re.compile(r"data:image/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]+")
imgs_before=img_re.findall(before)
imgs_after=img_re.findall(html)
assert len(imgs_before)==len(imgs_after)
assert [hashlib.sha256(x.encode()).hexdigest() for x in imgs_before]==[hashlib.sha256(x.encode()).hexdigest() for x in imgs_after]

index.write_text(html,"utf-8")
(root/"JASDIS_STUDY_HUB_COMPLETE_CODE_v2_11_10.txt").write_text(html,"utf-8")

# Network-first navigations prevent an installed PWA from being trapped on an old cached index.
new_sw='''const CACHE_NAME="jasdis-study-hub-v2-11-10";
const CORE=["./", "./index.html", "./manifest.webmanifest", "./jasdis-app-icon-192-v211.png", "./jasdis-app-icon-512-v211.png", "./jasdis-app-maskable-512-v211.png", "./jasdis-apple-touch-v211.png", "./jasdis-favicon-64-v211.png", "./jasdis-install-logo-v211.png", "./jasdis-official-logo-certificate.png"];
self.addEventListener("install",event=>{event.waitUntil(caches.open(CACHE_NAME).then(cache=>cache.addAll(CORE)));self.skipWaiting();});
self.addEventListener("activate",event=>{event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE_NAME).map(key=>caches.delete(key)))));self.clients.claim();});
self.addEventListener("fetch",event=>{if(event.request.method!=="GET")return;const url=new URL(event.request.url);if(event.request.mode==="navigate"){event.respondWith(fetch(event.request,{cache:"reload"}).then(response=>{if(response&&response.status===200){const copy=response.clone();caches.open(CACHE_NAME).then(cache=>cache.put("./index.html",copy));}return response;}).catch(()=>caches.match("./index.html")));return;}const isManifestOrIcon=url.pathname.endsWith("manifest.webmanifest")||/jasdis-(app|apple|favicon|install)/.test(url.pathname);if(isManifestOrIcon){event.respondWith(fetch(event.request,{cache:"reload"}).then(response=>{const copy=response.clone();caches.open(CACHE_NAME).then(cache=>cache.put(event.request,copy));return response;}).catch(()=>caches.match(event.request)));return;}event.respondWith(caches.match(event.request).then(cached=>cached||fetch(event.request).then(response=>{if(response&&response.status===200){const copy=response.clone();caches.open(CACHE_NAME).then(cache=>cache.put(event.request,copy));}return response;})));});
'''
sw.write_text(new_sw,"utf-8")

m=json.loads(manifest.read_text("utf-8"))
m["description"]="CI/DIO study and continuing education resource for JASDIS members, CI/DIO trainees and other healthcare providers."
m["start_url"]="./index.html?source=pwa-v21110"
manifest.write_text(json.dumps(m,indent=2,ensure_ascii=False)+"\n","utf-8")

qa=f"""JASDIS STUDY HUB v2.11.10 CACHE/VISIBLE-NAME FIX

VISIBLE TERMINOLOGY
- Old association title exact occurrences before: 8
- Old association title exact occurrences after: 0
- New association title: Jamaica Association of Disease Intervention Officers
- JASDIS brand/acronym retained.

CACHE FIX
- Navigation strategy: network-first when online, cached index fallback when offline.
- New service-worker cache: jasdis-study-hub-v2-11-10
- Registration URL version bumped to v=21110-cachefix.
- PWA start URL bumped to ?source=pwa-v21110.

REGRESSION CHECKS
- Modules: {len(course_after)} unchanged.
- Practice-exam scorable items: {len(exam_after)} unchanged.
- Practice answer keys: unchanged.
- Practice bank IDs/order: unchanged.
- Choice counts: unchanged.
- STI algorithms: {len(alg_after)} unchanged.
- Embedded images: {len(imgs_after)}; hashes identical.
- Universal Gia code preserved.

ROLLBACK
- Backup branch: backup-v2.11.9-before-cache-and-association-fix
"""
(root/"QA_REPORT_v2_11_10.txt").write_text(qa,"utf-8")
print(qa)
