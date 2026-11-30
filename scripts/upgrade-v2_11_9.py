from pathlib import Path
import re, json, hashlib

ROOT = Path(".")
INDEX = ROOT / "index.html"
SW = ROOT / "service-worker.js"
MANIFEST = ROOT / "manifest.webmanifest"
CLOUD_ENDPOINT = "https://universal-gia-staging.glenroygriffiths876.workers.dev/v1/jasdis-study-hub"

def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()

def git_blob_sha(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()

def extract_json_array(text, marker):
    pos = text.find(marker)
    if pos < 0:
        raise AssertionError(f"Missing marker: {marker}")
    start = text.find("[", pos)
    if start < 0:
        raise AssertionError(f"Missing array after: {marker}")
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start:i+1])
    raise AssertionError(f"Unterminated array: {marker}")

def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise AssertionError(f"{label}: expected 1 anchor, found {n}")
    return text.replace(old, new, 1)

if not INDEX.exists() or not SW.exists() or not MANIFEST.exists():
    raise SystemExit("Required live files are missing.")

before = INDEX.read_text("utf-8")
before_bytes = before.encode("utf-8")

if "UNIVERSAL GIA · JASDIS SOURCES ONLY" in before:
    print("v2.11.9 cloud integration already present; refusing duplicate patch.")
    raise SystemExit(0)

course_before = extract_json_array(before, "const courseData=")
exam_before = extract_json_array(before, "const practiceExamData=")
alg_before = extract_json_array(before, "const algorithmData=")
assert len(course_before) == 12, len(course_before)
assert len(exam_before) == 806, len(exam_before)
assert len(alg_before) == 15, len(alg_before)

image_payloads = []
def stash_image(m):
    image_payloads.append(m.group(0))
    return f"__JASDIS_IMAGE_PAYLOAD_{len(image_payloads)-1}__"
work = re.sub(r"data:image/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]+", stash_image, before)
image_hashes_before = [sha256_bytes(x.encode("ascii")) for x in image_payloads]

org_variants = [
    "Jamaica Association of Social Disease Intervention Specialists",
    "Jamaica Association of Social Disease Intervention Specialist",
    "Jamaica Association of Social Disease Intervention Sepcialists",
]
org_stash = []
for phrase in sorted(org_variants, key=len, reverse=True):
    while phrase in work:
        token = f"__JASDIS_ORG_NAME_{len(org_stash)}__"
        org_stash.append(phrase)
        work = work.replace(phrase, token, 1)

pre_sdis = len(re.findall(r"\bSDIS\b", work))
pre_full = len(re.findall(r"\bSocial Disease Intervention Specialist(?:s)?\b", work, re.I))

work = re.sub(r"\bSocial Disease Intervention Specialists\b", "Disease Intervention Officers", work, flags=re.I)
work = re.sub(r"\bSocial Disease Intervention Specialist\b", "Disease Intervention Officer", work, flags=re.I)
work = re.sub(r"\bSDIS\b", "DIO", work)

for i, phrase in enumerate(org_stash):
    work = work.replace(f"__JASDIS_ORG_NAME_{i}__", phrase)
for i, payload in enumerate(image_payloads):
    work = work.replace(f"__JASDIS_IMAGE_PAYLOAD_{i}__", payload)

old_run = "function runSearch(q=input.value.trim()){if(!ready)buildKnowledge();q=String(q||'').trim();if(!q){renderWelcome();return}input.value=q;saveRecent(q);const qObj=correctQuery(q);const bank=bankLookup(q);if(bank){renderBank(bank,qObj);return}const matches=searchDocs(qObj,12);renderGeneral(qObj,matches)}"
if old_run not in work:
    raise AssertionError("Exact Gia runSearch anchor not found. Refusing unsafe patch.")

cloud_block = r'''
const GIA_CLOUD_ENDPOINT=''' + repr(CLOUD_ENDPOINT) + r''';
const GIA_CLOUD_TIMEOUT=18000;
const giaCloudHistory=[];
let giaCloudBusy=false;
function giaCloudSources(matches){
  const picked=uniqueSources(matches,6).slice(0,6);
  return picked.map(x=>{
    const d=x[1];
    return {
      title:String(d.source||d.title||'JASDIS source').slice(0,180),
      page:Number.isInteger(d.page)&&d.page>0?d.page:null,
      section:String(d.section||d.title||'').slice(0,180),
      text:String(d.text||'').replace(/\s+/g,' ').trim().slice(0,650)
    };
  }).filter(s=>s.text.length>20);
}
async function askUniversalGia(message,sources){
  if(!navigator.onLine||!sources.length)throw new Error('offline');
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),GIA_CLOUD_TIMEOUT);
  try{
    const response=await fetch(GIA_CLOUD_ENDPOINT,{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({
        message:String(message).slice(0,1200),
        history:giaCloudHistory.slice(-4).map(m=>({role:m.role,content:String(m.content).slice(0,600)})),
        sources
      }),
      signal:controller.signal
    });
    if(!response.ok)throw new Error('gateway '+response.status);
    const data=await response.json();
    if(typeof data.reply!=='string'||!data.reply.trim())throw new Error('invalid reply');
    const reply=data.reply.trim();
    giaCloudHistory.push({role:'user',content:String(message).slice(0,800)},{role:'assistant',content:reply.slice(0,1200)});
    if(giaCloudHistory.length>8)giaCloudHistory.splice(0,giaCloudHistory.length-8);
    return reply;
  } finally {
    clearTimeout(timer);
  }
}
function renderUniversalGiaAnswer(qObj,matches,reply){
  const top=uniqueSources(matches,5);
  const [cls,label]=evidenceClass(matches);
  const safeReply=esc(reply).replace(/\n/g,'<br>');
  results.innerHTML=`${qObj.corrected?`<div class="jasdis-gia-correction">I'm reading <b>${esc(qObj.original)}</b> as <b>${esc(qObj.phrase)}</b>.</div>`:''}<article class="jasdis-gia-answer"><div class="jasdis-gia-answer-head"><span>UNIVERSAL GIA · JASDIS SOURCES ONLY</span><h3>${esc(titleFor(qObj))}</h3><p>Cloudflare-assisted explanation grounded only in JASDIS evidence retrieved for this question. If cloud access fails, Gia automatically uses the existing local source-grounded engine.</p><div class="jasdis-gia-evidence ${cls}">${label}</div></div><div class="jasdis-gia-answer-body"><p>${safeReply}</p></div><div class="jasdis-gia-source-title">Evidence supplied to Gia</div><div class="jasdis-gia-source-list">${top.map(x=>sourceRow(x[1])).join('')}</div><div class="jasdis-gia-actions"><button class="jasdis-gia-action" data-gia-copy="1">Copy answer</button><button class="jasdis-gia-action" data-gia-speak="1">Read answer aloud</button><button class="jasdis-gia-action" data-gia-report="1">Report answer</button></div>${followupHtml(matches,qObj)}</article>`;
}
async function runSearch(q=input.value.trim()){
  if(!ready)buildKnowledge();
  q=String(q||'').trim();
  if(!q){renderWelcome();return}
  if(giaCloudBusy)return;
  input.value=q;
  saveRecent(q);
  const qObj=correctQuery(q);
  const bana=bankLookup(q);
  if(bank){renderBank(bank,qObj);return}
  const matches=searchDocs(qObj,12);
  if(!matches.length){renderGeneral(qObj,matches);return}
  const sources=giaCloudSources(matches);
  giaCloudBusy=true;
  const searchBtn=$('jasdisGiaSearchBtn');
  if(searchBtn)searchBtn.disabled=true;
  statusText.textContent='Gia is checking approved JASDIS sources...';
  try{
    const reply=await askUniversalGia(q,sources);
    renderUniversalGiaAnswer(qObj,matches,reply);
    statusText.textContent='Gia ready · Universal Gia · JASDIS sources only';
  }catch(e){
    renderGeneral(qObj,matches);
    statusText.textContent='Gia ready · local source-grounded fallback';
  }finally{
    giaCloudBusy=false;
    if(searchBtn)searchBtn.disabled=false;
  }
}'''
work = replace_once(work, old_run, cloud_block, "Gia runSearch")

work = work.replace(
    '<footer class="jasdis-gia-foot"><strong>Private/local:</strong> Gia’s core search runs inside this browser and makes no Chatbase/OpenAI/Gemini call. Avoid entering names or identifiable patient information. For patient-specific decisions, follow current MOHW guidance and authorised clinical pathways.</footer>',
    '<footer class="jasdis-gia-foot"><strong>Source-grounded:</strong> When online, Gia may use the Beginning Concepts Universal Gia Cloudflare brain only with JASDIS evidence passages retrieved for your question. If Cloudflare is unavailable, the existing local source-grounded answer runs automatically. Avoid entering names or identifiable patient information. For patient-specific decisions, follow current MOHW guidance and authorised clinical pathways.</footer>'
)
work = work.replace(
    '<div class="jasdis-gia-privacy"><b>No AI-token usage:</b> core answers are produced locally from embedded source text. Gia does not send your question to Chatbase, OpenAI or Gemini.</div>',
    '<div class="jasdis-gia-privacy"><b>Universal + local:</b> when online, Gia can use the Cloudflare Universal Gia brain with only the JASDIS evidence retrieved for your question. If unavailable, the existing local source-grounded engine answers automatically. No Chatbase connection is used.</div>'
)
work = work.replace("statusText.textContent='Gia ready · local source-grounded search';", "statusText.textContent='Gia ready · universal + local source-grounded search';")
work = work.replace("const GIA_VERSION='2026.08-v2.11.8';", "const GIA_VERSION='2026.11-v2.11.9';")

role_check = work
for phrase in org_variants:
    role_check = role_check.replace(phrase, "")
remaining_sdis = len(re.findall(r"\bSDIS\b", role_check))
remaining_full = len(re.findall(r"\bSocial Disease Intervention Specialist(?:s)?\b", role_check, re.I))
dio_count = len(re.findall(r"\bDIO\b", role_check))
assert remaining_sdis == 0, f"Standalone SDIS remains: {remaining_sdis}"
assert remaining_full == 0, f"Old full role title remains: {remaining_full}"
assert dio_count >= 1200, f"Unexpectedly low DIO count: {dio_count}"
assert "Disease Intervention Officer" in role_check
assert "UNIVERSAL GIA · JASDIS SOURCES ONLY" in work
assert CLOUD_ENDPOINT in work

images_after = re.findall(r"data:image/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]+", work)
assert len(images_after) == len(image_payloads), (len(images_after), len(image_payloads))
assert [sha256_bytes(x.encode("ascii")) for x in images_after] == image_hashes_before

course_after = extract_json_array(work, "const courseData=")
exam_after = extract_json_array(work, "const practiceExamData=")
alg_after = extract_json_array(work, "const algorithmData=")
assert len(course_after) == len(course_before) == 12
assert len(exam_after) == len(exam_before) == 806
assert len(alg_after) == len(alg_before) == 15
assert [m.get("id") for m in course_after] == [m.get("id") for m in course_before]
assert [q.get("bankId") for q in exam_after] == [q.get("bankId") for q in exam_before]
assert [q.get("answer") for q in exam_after] == [q.get("answer") for q in exam_before]
assert [len(q.get("choices",[])) for q in exam_after] == [len(q.get("choices",[])) for q in exam_before]
assert [a.get("figure") for a in alg_after] == [a.get("figure") for a in alg_before]

INDEX.write_text(work, "utf-8")
(ROOT / "JASDIS_STUDY_HUB_COMPLETE_CODE_v2_11_9.txt").write_text(work, "utf-8")

manifest = json.loads(MANIFEST.read_text("utf-8"))
old_desc = manifest.get("description","")
new_desc = re.sub(r"\bSocial Disease Intervention Specialists\b", "Disease Intervention Officers", old_desc, flags=re.I)
new_desc = re.sub(r"\bSocial Disease Intervention Specialist\b", "Disease Intervention Officer", new_desc, flags=re.I)
new_desc = re.sub(r"\bSDIS\b", "DIO", new_desc)
manifest["description"] = new_desc
MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", "utf-8")

sw_before = SW.read_text("utf-8")
assert 'jasdis-study-hub-v2-11-8' in sw_before
sw_after = sw_before.replace('jasdis-study-hub-v2-11-8','jasdis-study-hub-v2-11-9')
assert sw_before.replace('jasdis-study-hub-v2-11-8','CACHE_VERSION') == sw_after.replace('jasdis-study-hub-v2-11-9','CACHE_VERSION')
SW.write_text(sw_after, "utf-8")

qa = f'''JASDIS STUDY HUB v2.11.9 QA REPORT

Base Git blob SHA: {git_blob_sha(before_bytes)}
Updated Git blob SHA: {git_blob_sha(work.encode("utf-8"))}

CONTROLLED TERMINOLOGY MIGRATION
- Standalone SDIS references before: {pre_sdis}
- Full old role-title references before: {pre_full}
- Standalone SDIS references after, outside protected JASDIS organisation name: {remaining_sdis}
- Full old role-title references after, outside protected JASDIS organisation name: {remaining_full}
- DIO references after: {dio_count}
- Disease Intervention Officer references present: YES
- JASDIS organisation-name occurrences protected exactly: {len(org_stash)}

STRUCTURAL REGRESSION CHECKS
- Modules: {len(course_after)} (unchanged)
- Practice-exam scorable items: {len(exam_after)} (unchanged)
- STI algorithms: {len(alg_after)} (unchanged)
- Embedded image payloads: {len(images_after)}; hashes identical: YES
- Course module IDs/order identical: YES
- Practice bank IDs/order identical: YES
- Practice answer keys identical: YES
- Practice choice counts identical: YES
- Algorithm figure IDs/order identical: YES
- Service-worker logic unchanged except cache version: YES

UNIVERSAL GIA CONNECTION
- Endpoint: {CLOUD_ENDPOINT}
- Application tenant: jasdis-study-hub
- Cloud requests send learner question, short recent Gia context, and up to 6 locally retrieved JASDIS evidence passages.
- Existing local Gia remains automatic fallback on offline/error/timeout/quota failure.
- No Chatbase connection introduced.
- No Beginning Concepts, WRHA or Social Protection tenant knowledge is sent by the JASDIS frontend.

LIVE FILES CHANGED
- index.html
- service-worker.js
- manifest.webmanifest
- New exact text mirror: JASDIS_STUDY_HUB_COMPLETE_CODE_v2_11_9.txt
'''
(ROOT / "QA_REPORT_v2_11_9.txt").write_text(qa, "utf-8")
print(qa)
