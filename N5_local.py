"""Small local demo for English-speaking Japanese learners. Python 3.10+ standard library.

Run: python N5_local.py                    # local UI and POST /ask on port 8000
     python N5_local.py --port 8010        # if 8000 is busy (original app uses 8000)
     python N5_local.py --no-browser       # API and UI, no automatic tab
     python N5_local.py --ask "I washed my cup." --to ja
     python N5_local.py --ask "あめ" --mode vocabulary

Translation uses PLaMo's PFML3 via Ollama, in the same format as N5_compare.py.
https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF
The practice tab generates a single question with Qwen. It does not grade the student.
The vocabulary and grammar tabs use small embedded English study cards. No downloads.
This module is a standalone demo. It does not modify the original app, models or results.
"""
import argparse
import html
import json
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

PLAMO = "hf.co/pfnet/plamo-3-translate-2b-GGUF:Q4_K_M"
QWEN = "qwen3:4b-instruct"
OLLAMA = "http://127.0.0.1:11434/api/"
MODES = {"translation": "Translate", "vocabulary": "Words", "grammar": "Grammar", "chat": "Practice"}
DIRECTIONS = {"auto":"Detect language", "ja":"English → Japanese", "en":"Japanese → English"}
JP = re.compile(r"[ぁ-ゖァ-ヺ一-鿿々ー]")
LIMIT = threading.BoundedSemaphore(1)

# Short study cards. The headword index and kana index both allow multiple matches.
CARDS = """行く	いく	to go	あした、駅に行きます。	I will go to the station tomorrow.
食べる	たべる	to eat	朝、パンを食べます。	I eat bread in the morning.
飲む	のむ	to drink	お茶を飲みます。	I drink tea.
読む	よむ	to read	新聞を読みます。	I read the newspaper.
書く	かく	to write	名前を書きます。	I write my name.
帰る	かえる	to return home	七時に帰ります。	I go home at seven.
話す	はなす	to speak	日本語を話します。	I speak Japanese.
見る	みる	to see or watch	映画を見ます。	I watch a movie.
水	みず	water	冷たい水をください。	Cold water, please.
お茶	おちゃ	tea	お茶は熱いです。	The tea is hot.
本	ほん	book	この本はおもしろいです。	This book is interesting.
学校	がっこう	school	学校は近いです。	The school is nearby.
学生	がくせい	student	姉は学生です。	My older sister is a student.
先生	せんせい	teacher	父は先生です。	My father is a teacher.
人	ひと	person	あの人はだれですか。	Who is that person?
猫	ねこ	cat	猫は寝ています。	The cat is sleeping.
犬	いぬ	dog	犬と歩きます。	I walk with my dog.
今日	きょう	today	今日は寒いです。	It is cold today.
明日	あした	tomorrow	明日は休みです。	Tomorrow is a day off.
昨日	きのう	yesterday	昨日は雨でした。	It rained yesterday.
駅	えき	station	駅はどこですか。	Where is the station?
雨	あめ	rain	雨が降っています。	It is raining.
飴	あめ	candy	飴を一つください。	One piece of candy, please.
友達	ともだち	friend	友達に会います。	I will meet a friend.
電車	でんしゃ	train	電車が来ました。	The train has arrived.
姉	あね	my older sister	姉は大学生です。	My older sister is a university student.
妹	いもうと	younger sister	妹は十歳です。	My younger sister is ten years old.
兄	あに	my older brother	兄は医者です。	My older brother is a doctor.
弟	おとうと	younger brother	弟はサッカーが好きです。	My younger brother likes soccer.
机	つくえ	desk	机の上に本があります。	There is a book on the desk.
図書館	としょかん	library	図書館で勉強します。	I study at the library.
借りる	かりる	to borrow or rent	図書館で本を借ります。	I borrow a book from the library.
もらう	もらう	to receive	友達に花をもらいました。	I received flowers from a friend.
あげる	あげる	to give	妹にりんごをあげました。	I gave my younger sister an apple.
窓	まど	window	窓を閉めてください。	Please close the window.
高い	たかい	high, tall or expensive	この時計は高いです。	This watch is expensive.
安い	やすい	inexpensive	このかばんは安いです。	This bag is inexpensive.
一日	いちにち	one day as a period of time	一日休みます。	I take one day off.
一日	ついたち	first day of the month	今日は五月一日です。	Today is May first.
一日中	いちにちじゅう	all day	一日中、家にいました。	I was at home all day.
四月	しがつ	April	四月に日本に行きます。	I will go to Japan in April.
朝ごはん	あさごはん	breakfast	朝ごはんを食べます。	I eat breakfast.
趣味	しゅみ	hobby	趣味は読書です。	My hobby is reading.
勉強する	べんきょうする	to study	毎日、日本語を勉強します。	I study Japanese every day.
公園	こうえん	park	公園まで歩きます。	I walk to the park.
歩く	あるく	to walk	毎朝歩きます。	I walk every morning."""
WORDS = [tuple(row.split("\t")) for row in CARDS.splitlines()]
GRAMMAR = {
 "past": ("〜ました / 〜ませんでした", "Polite past",
          "For a polite verb in the past, use the same stem with ました for an affirmative statement and ませんでした for a negative one.\n\n読みました　よみました　read (past)\n読みませんでした　よみませんでした　did not read\n\n昨日は新聞を読みませんでした。\nI did not read the newspaper yesterday."),
 "location": ("に / で", "Destination or activity",
          "With a movement verb, に can mark a destination. With an activity verb, で can mark where it happens. These particles also have other uses.\n\n公園に行きます。\nI go to the park.\n\n公園で走ります。\nI run in the park."),
 "topic": ("は / が", "Topic and focus",
          "は introduces what the sentence is about. It can also contrast topics. It does not always identify the subject. In this pattern, が identifies what is liked.\n\n私は音楽が好きです。\nI like music.\n\n私は sets the topic. 音楽が identifies what I like."),
 "exist": ("います / あります", "Saying what is there",
          "When saying what is present, typically use います for people and animals, and あります for ordinary objects. The location can take に.\n\n公園に鳥がいます。\nThere is a bird in the park.\n\n公園にベンチがあります。\nThere is a bench in the park."),
 "object": ("を", "Direct object",
          "The particle を marks the direct object in this example. In standard speech, pronounce this particle like お.\n\nりんごを食べます。\nI eat an apple.\n\nThe apple is the thing being eaten."),
 "omit": ("私は …", "Leaving out a topic",
          "Omit the topic if the listener can work it out. A sentence without an explicit topic can refer to you or to someone else.\n\n田中さんは先生ですか。\nIs Tanaka a teacher?\n\nはい、先生です。\nYes, Tanaka is a teacher."),
 "exchange": ("あげます / もらいます", "Giving and receiving",
          "あげます describes giving. もらいます describes receiving. For borrowing something you plan to return, use 借ります.\n\n姉に花をあげました。\nI gave my older sister flowers.\n\n姉に花をもらいました。\nI received flowers from my older sister."),
 "time": ("時 / 時間 / ごろ", "Clock time and duration",
          "時 marks the hour. 時間 expresses a duration in hours. ごろ makes a clock time approximate.\n\n三時に出ます。\nI leave at three.\n\n三時ごろに出ます。\nI leave around three.\n\n三時間勉強します。\nI study for three hours."),
}

def clean(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Enter a short sentence, word or topic.")
    text=text.strip()
    if len(text)>350 or any(ord(ch)<32 for ch in text) or "<|" in text or "|>" in text:
        raise ValueError("Use one plain line of up to 350 characters without model control tags.")
    return text

def vocab(text):
    word = unicodedata.normalize("NFKC", text)
    word = re.sub(r"^what does\s+(.+?)\s+mean\s*\??$|^explain\s+(?:the word\s+)?(.+?)$",
                  lambda m: m[1] or m[2], word, flags=re.I).strip(" 「」?!。.")
    found = [r for r in WORDS if word in r[:2]]
    if not found:
        return "No match in the starter cards. Try the dictionary form or choose a word from the list."
    msg = ["More than one entry matches. Use the sentence to choose a meaning."] if len(found)>1 else []
    for spelling,reading,sense,example,english in found:
        msg.append(f"{spelling}　【{reading}】\n{sense}\n\n{example}\n{english}")
    return "\n\n".join(msg)

def post(path, payload):
    req=urllib.request.Request(OLLAMA+path, json.dumps(payload,ensure_ascii=False).encode("utf-8"),
                               {"Content-Type":"application/json"})
    try:
        # Keep calls local even when a proxy is configured.
        with LIMIT, urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=100) as response:
            result=json.load(response)
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            raise RuntimeError("Missing model. In PowerShell, run ollama pull "+payload["model"]) from ex
        raise RuntimeError(f"Ollama returned HTTP {ex.code}. Check the model with ollama list.") from ex
    except (OSError,ValueError) as ex:
        raise RuntimeError("Open Ollama, check ollama list in PowerShell, then try again.") from ex
    if not isinstance(result,dict) or result.get("error"):
        raise RuntimeError("Unexpected response from the local Ollama server.")
    if result.get("done_reason")=="length" or result.get("done") is False:
        raise RuntimeError("The reply was cut off. Try a shorter input.")
    msg=result.get("message",{})
    out=result.get("response") if path=="generate" else msg.get("content") if isinstance(msg,dict) else None
    if not isinstance(out,str) or not out.strip() or "<|" in out:
        raise RuntimeError("No complete reply was returned. Try a different sentence.")
    return out.strip()

def translate(text, target="auto"):
    prefix=re.match(r"^translate (?:into|to) (?:simple N5 )?(Japanese|English)\s*:\s*",text,re.I)
    if prefix:
        given="ja" if prefix[1].lower()=="japanese" else "en"
        if target not in ("auto",given):
            raise ValueError("Choose the same direction in the menu and the text.")
        text=clean(text[prefix.end():])
        target=given
    if target=="auto":
        if JP.search(text):
            target="en"
        elif re.search("[A-Za-z]",text):
            target="ja"
        else:
            raise ValueError("Choose a direction or enter an English or Japanese sentence.")
    if target not in ("en","ja"):
        raise ValueError("Choose English or Japanese.")
    form="<|plamo:key|>form<|plamo:val|>polite" if target=="ja" else ""
    prompt=("<|plamo:tag|>dataset<|plamo:msg|>translation"
            "<|plamo:tag|>input<|plamo:msg|>"+text+
            "<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>"+target+
            form+"<|plamo:msg|>")
    body={"model":PLAMO,"raw":True,"prompt":prompt,"stream":False,"keep_alive":"3m",
          "options":{"temperature":0,"seed":42,"num_predict":96,"num_ctx":2048,
                     "stop":["<|plamo:tag|>","<|plamo:bos|>"]}}
    answer=post("generate",body)
    hints=[]
    # These are advisory signals only. Never replace the model's translation.
    if target=="en":
        for kanji,sense,role in (("兄","older","brother"),("姉","older","sister"),
                                 ("弟","younger","brother"),("妹","younger","sister")):
            if re.search(r"(?<![一-鿿])"+kanji+r"(?![一-鿿])",text) and role in answer.lower():
                adjectives=r"\b(elder|older|big)\b" if sense=="older" else r"\b(younger|little)\b"
                if not re.search(adjectives,answer,re.I):
                    hints.append(f"Check the age detail. {kanji} can mean “{sense} {role}”.")
        if "さん" in text and re.search(r"\b(Mr|Ms|Mrs|Miss)\b",answer,re.I):
            hints.append("Check the title. さん alone does not specify a person's gender.")
    elif re.search(r"\bwindow\b",text,re.I) and "ウィンドウ" in answer:
        hints.append("For a physical window, 窓 is usually clearer. ウィンドウ may suggest a computer window.")
    return answer,hints

def question(topic):
    if len(topic)>100:
        raise ValueError("Enter a short topic for a practice question.")
    req=dict(model=QWEN,stream=False,keep_alive="3m",
             options=dict(temperature=0,seed=42,num_predict=80,num_ctx=2048),
             messages=[dict(role="system",content="Ask the learner exactly one short question in polite beginner Japanese about their topic. End in か？. Output only the Japanese question. No English, readings, advice or answers."),
                       dict(role="user",content=topic)])
    out=post("chat",req)
    if (len(out)>90 or not JP.search(out) or not re.fullmatch(r"[^！？?。!\nA-Za-z]+か[？?。]",out)):
        raise RuntimeError("No single practice question was returned. Try a different topic.")
    return out

def ask(mode,text,target="auto"):
    text=clean(text)
    start=time.monotonic()
    notes=[]
    if mode=="translation":
        answer,notes=translate(text,target)
        src="PLaMo 3 Translate 2B"
    elif mode=="vocabulary":
        answer=vocab(text)
        src="Local word cards"
    elif mode=="grammar":
        if text not in GRAMMAR:
            raise ValueError("Select one of the grammar topics.")
        title,en,lesson=GRAMMAR[text]
        answer=f"{title}　·　{en}\n\n{lesson}"
        src="Local grammar cards"
    elif mode=="chat":
        answer=question(text)
        src="Qwen3 4B Instruct · experimental question"
    else:
        raise ValueError("Unknown mode.")
    return dict(response=answer,mode=mode,source=src,notes=notes,seconds=round(time.monotonic()-start,3))


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f6f5f0;color:#153637;font:16px/1.48 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{width:min(840px,93%);margin:5vh auto 45px}.bar,.line{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px}
.bar{border-top:5px solid #163b38;padding:16px 0 5px;color:#206351;font-weight:650;font-size:13px;letter-spacing:.07em}
h1{font-size:clamp(29px,5vw,43px);line-height:1.13;margin:15px 0;letter-spacing:-.04em}p{margin:.45em 0}
nav{display:flex;flex-wrap:wrap;gap:3px;margin:20px 0 12px}nav a{font-size:15px;font-weight:620;padding:9px 15px;color:#395252;text-decoration:none;border-radius:20px}
nav a:hover{background:#e2ebe4}a.active,button{background:#145e52;color:#fff}
section,form{padding:clamp(16px,3vw,26px);background:white;border:1px solid #d5dfd9;border-radius:14px;margin:12px 0}
label{font-weight:680;display:block;font-size:18px}button,input,select{font:inherit;padding:11px 13px;border:1px solid #b3c2bd;border-radius:8px;max-width:100%;background:#fff;color:inherit}
input,select.wide{display:block;width:100%;font-size:19px;margin:12px 0 16px}select{font-size:15px}button{background:#145e52;border-color:#145e52;color:#fff;cursor:pointer;font-weight:600}button:hover{background:#104840}
a:focus-visible,button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #d39539}
small,.hint,details{font-size:14px;color:#526968}.answer{font-size:clamp(19px,3vw,24px);white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55;margin:.6em 0 .1em}
.grammar .answer{font-size:18px}.source{font-size:14px;color:#186252;font-weight:650}.note{border-left:3px solid #bd8234;padding:8px 11px;background:#fff5df;color:#654314;margin-top:12px}
.err{background:#fff2ec;color:#85371b;overflow-wrap:anywhere}summary{cursor:pointer;margin-top:14px}.word{display:inline-block;padding:6px 10px;margin:3px;text-decoration:none;color:#154e4a;background:#edf3ee;border-radius:5px}
footer{padding:6px 4px;color:#526968;font-size:13px}@media(max-width:500px){nav a{font-size:14px;padding:8px 9px}main{margin-top:18px}.bar{font-size:12px}}
"""
def page(mode,text="",target="auto",result=None,error=""):
    from urllib.parse import quote
    esc=html.escape
    def options(index,selected):
        return "".join('<option value="'+esc(k)+'"'+(' selected' if k==selected else '')+'>'+esc(v)+'</option>' for k,v in index.items())
    menu=''.join(f'<a class="{"active" if key==mode else ""}" href="/?mode={key}">{label}</a>' for key,label in MODES.items())
    label,tip,example,button={
        "translation":("One short sentence","Use the sentence itself. Choose a direction for mixed text.","I walked to the park this morning.","Translate"),
        "vocabulary":("Japanese word","Type kanji or kana. Use the dictionary form for a verb.","あめ","Look up"),
        "grammar":("Grammar guide","Pick a pattern to see its meaning and examples.","","Read card"),
        "chat":("Practice topic","Get one question to answer out loud. This experimental mode does not evaluate your answer.","A weekend with friends","Ask a question")
    }[mode]
    field=f'<input autocomplete="off" type="text" name="text" id="text" maxlength="{100 if mode=="chat" else 350}" value="{esc(text)}" placeholder="{esc(example)}" required>'
    extra=""
    if mode=="vocabulary":
        extra='<details><summary>Browse '+str(len(WORDS))+' starter cards</summary><p>'
        extra+=''.join(f'<a class="word" lang="ja" href="/?mode=vocabulary&amp;word={quote(word)}">{esc(word)}</a>' for word in dict.fromkeys(r[0] for r in WORDS))
        extra+='</p></details>'
    if mode=="grammar":
        cards={k:f"{v[0]} · {v[1]}" for k,v in GRAMMAR.items()}
        field='<select class="wide" name="text" id="text">'+options(cards,text)+'</select>'
    choose='<select name="to" aria-label="Translation direction">'+options(DIRECTIONS,target)+'</select>' if mode=="translation" else ''
    body=""
    if result:
        notes=''.join('<p class="note">'+esc(w)+'</p>' for w in result['notes'])
        body=f"""<section class="{mode}"><div class="line"><span class="source">{esc(result['source'])}</span>
            <small>{round(result['seconds']*1000)} ms</small></div>
            <div class="answer">{esc(result['response'])}</div>{notes}</section>"""
    if error:
        body='<section class="err">'+esc(error)+'</section>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>Japanese practice · {MODES[mode]}</title><style>{STYLE}</style></head>
    <body><main><div class="bar"><span lang="ja">日本語　/　BEGINNER JAPANESE</span><span>LOCAL SESSION</span></div>
    <h1>Japanese practice</h1><nav aria-label="Learning mode">{menu}</nav>
    <form action="/study" method="post"><input type="hidden" name="mode" value="{mode}">
    <div class="line"><label for="text">{label}</label>{choose}</div><p class="hint">{tip}</p>{field}
    <button type="submit">{button}</button>{extra}</form>{body}
    <footer>Translations and questions are generated locally and may contain errors. Words and grammar come from a small set of study cards. No conversation history is stored.</footer></main></body></html>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def send(self,value,code=200):
        if isinstance(value,str):
            body=value.encode("utf-8")
            typ="text/html"
        else:
            body=json.dumps(value,ensure_ascii=False).encode("utf-8")
            typ="application/json"
        self.send_response(code)
        self.send_header("Content-Type",typ+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.end_headers()
        self.wfile.write(body)
    def allowed(self):
        names=[f"{h}:{self.server.server_port}" for h in ("localhost","127.0.0.1")]
        host=self.headers.get("Host","").lower()
        origin=self.headers.get("Origin")
        if host not in names or (origin is not None and origin!="http://"+host):
            self.send({"detail":"Use the local address shown in the terminal."},403)
            return False
        return True
    def do_GET(self):
        if not self.allowed(): return
        path,_,query=self.path.partition("?")
        if path=="/modes":
            return self.send({"available_modes":list(MODES)})
        if path=="/health":
            return self.send({"status":"ok","service":"N5 local"})
        if path!="/":
            return self.send({"detail":"Not found."},404)
        args=parse_qs(query)
        mode=args.get("mode",["translation"])[0]
        if mode not in MODES:
            return self.send({"detail":"Unknown mode."},400)
        word=args.get("word",[""])[0]
        if mode=="vocabulary" and word in (r[0] for r in WORDS):
            return self.send(page(mode,word,result=ask(mode,word)))
        self.send(page(mode))
    def do_POST(self):
        if not self.allowed(): return
        if self.path not in ("/ask","/study"):
            return self.send({"detail":"Use /ask or /study."},404)
        api=self.path=="/ask"
        mode="translation"
        text=""
        target="auto"
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=8192:
                raise ValueError("Invalid request size.")
            kind=self.headers.get_content_type()
            if kind!=("application/json" if api else "application/x-www-form-urlencoded"):
                raise ValueError("Incorrect content type.")
            raw=self.rfile.read(n).decode("utf-8")
            req=json.loads(raw) if api else {k:v[0] for k,v in parse_qs(raw,keep_blank_values=True,max_num_fields=6).items()}
            if not isinstance(req,dict) or not all(isinstance(req.get(k,""),str) for k in ("text","mode","to")):
                raise ValueError("Expected text and mode strings.")
            if req.get("mode") not in MODES:
                raise ValueError("Unsupported mode.")
            mode=req["mode"]
            text=req.get("text","")
            target=req.get("to","auto")
            if target not in DIRECTIONS: raise ValueError("Invalid direction.")
            answer=ask(mode,text,target)
            return self.send(answer if api else page(mode,text,target,result=answer))
        except (ValueError,RuntimeError,RecursionError) as err:
            self.send({"detail":str(err)} if api else page(mode,text,target,error=str(err)),502 if isinstance(err,RuntimeError) else 400)

def main():
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    p=argparse.ArgumentParser(description="Japanese learner demo. Local Ollama, no Python dependencies.")
    p.add_argument("--port",default=8000,type=int)
    p.add_argument("--no-browser",action="store_true")
    p.add_argument("--ask",help="Answer once in the terminal instead of starting the web page.")
    p.add_argument("--mode",choices=MODES,default="translation")
    p.add_argument("--to",choices=DIRECTIONS,default="auto")
    args=p.parse_args()
    if args.ask is not None:
        reply=ask(args.mode,args.ask,args.to)
        print(reply["response"])
        for note in reply["notes"]:
            print("Note:",note)
        return
    if not 1<=args.port<=65535:
        p.error("Choose a port between 1 and 65535.")
    try:
        server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    except OSError as err:
        raise SystemExit(f"Cannot use port {args.port}. Try --port 8010 or another free port. {err}")
    site=f"http://127.0.0.1:{server.server_port}/"
    print("Japanese practice is ready at",site,flush=True)
    print("Press Ctrl+C to stop the server. Keep Ollama open for Translate and Practice.",flush=True)
    with server:
        if not args.no_browser:
            threading.Thread(target=webbrowser.open,args=(site,),daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,OSError) as exc:
        raise SystemExit(str(exc))
