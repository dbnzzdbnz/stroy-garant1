from pathlib import Path
import json, os, re, urllib.request
from html.parser import HTMLParser

URLS = {
 "soft_blind_area": "https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/myagkaya-otmostka-vokrug-doma/",
 "winter_demolition": "https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazhnye-raboty-zimoy/",
 "old_house_demolition": "https://stroy-garant1.ru/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-starykh-domov/"
}
class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts=[]
        self.title_on=False
        self.main_depth=0
        self.main_seen=False
        self.main_parts=[]
        self.body_parts=[]
        self.hstack=[]
        self.headings=[]
        self.meta={}
        self.canonical=None
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="title": self.title_on=True
        if tag=="main": self.main_seen=True; self.main_depth+=1
        if tag=="meta":
            key=(a.get("name") or a.get("property") or "").lower()
            if key: self.meta[key]=a.get("content","")
        if tag=="link" and "canonical" in (a.get("rel") or "").lower().split():
            self.canonical=a.get("href")
        if tag in ("h1","h2","h3"):
            self.hstack.append([tag,[]])
    def handle_endtag(self, tag):
        if tag=="title": self.title_on=False
        if tag=="main" and self.main_depth: self.main_depth-=1
        if self.hstack and tag==self.hstack[-1][0]:
            h=self.hstack.pop()
            self.headings.append({"level":h[0],"text":" ".join(h[1]).strip()})
    def handle_data(self, data):
        s=data.strip()
        if not s: return
        if self.title_on: self.title_parts.append(s)
        self.body_parts.append(s)
        if self.main_depth: self.main_parts.append(s)
        for h in self.hstack: h[1].append(s)

def inspect(name,url):
    req=urllib.request.Request(url,headers={"User-Agent":"CloudSandbox-ReadOnly-Audit/1.0","Accept":"text/html"})
    try:
        with urllib.request.urlopen(req,timeout=25) as res:
            raw=res.read(6*1024*1024+1)
            body=raw[:6*1024*1024].decode("utf-8",errors="replace")
            parser=PageParser(); parser.feed(body)
            headers={k.lower():v for k,v in res.headers.items()}
            main_text=" ".join(parser.main_parts if parser.main_seen else parser.body_parts)
            words=re.findall(r"\b[\wА-Яа-яЁё-]+\b",main_text)
            all_text=" ".join(parser.body_parts)
            return {
                "key":name,"requested_url":url,"final_url":res.geturl(),"http_status":res.status,
                "title":" ".join(parser.title_parts),
                "description":parser.meta.get("description"),
                "robots_meta":parser.meta.get("robots"),
                "googlebot_meta":parser.meta.get("googlebot"),
                "yandex_meta":parser.meta.get("yandex"),
                "x_robots_tag":headers.get("x-robots-tag"),
                "canonical":parser.canonical,
                "h1":[x["text"] for x in parser.headings if x["level"]=="h1"],
                "h2":[x["text"] for x in parser.headings if x["level"]=="h2"],
                "h3":[x["text"] for x in parser.headings if x["level"]=="h3"],
                "main_word_count":len(words),
                "main_text_excerpt":main_text[:1200],
                "has_placeholder_terms":bool(re.search(r"заглушк|страница в разработке|скоро появится|текст будет добавлен",all_text,re.I)),
                "response_bytes_read":len(raw),
            }
    except Exception as e:
        return {"key":name,"requested_url":url,"error":type(e).__name__+": "+str(e)}

results=[inspect(k,u) for k,u in URLS.items()]
report={"status":"success","mode":"read_only","pages":results,"note":"Public HTTP GET only; no website files or database records were changed."}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"rendered-page-state.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
for p in results:
    print("PAGE="+p["key"]+" STATUS="+str(p.get("http_status",p.get("error"))))
    print("TITLE="+str(p.get("title")))
    print("ROBOTS="+str(p.get("robots_meta"))+" X_ROBOTS="+str(p.get("x_robots_tag")))
    print("CANONICAL="+str(p.get("canonical")))
    print("H1="+json.dumps(p.get("h1"),ensure_ascii=True))
    print("MAIN_WORDS="+str(p.get("main_word_count"))+" PLACEHOLDER="+str(p.get("has_placeholder_terms")))
print("RENDERED_PAGE_AUDIT=SUCCESS")
