"""Local Japanese tutor comparison, Python 3.10+ and Ollama. No pip dependencies.

    python N5_compare.py
    python N5_compare.py --full
    python N5_compare.py --models qwen gemma
    python N5_compare.py --ask "I did not drink tea yesterday." --to ja

Run from any folder. Only 127.0.0.1 is contacted. No models are downloaded.
See https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF for PFML3.
References are original diagnostic suggestions, not official JLPT answers.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import random
import statistics
import sys
import time
import urllib.error
import urllib.request

HOST = "http://127.0.0.1:11434/api/"
MODELS = {
    "qwen": "qwen3:4b-instruct",
    "plamo": "hf.co/pfnet/plamo-3-translate-2b-GGUF:Q4_K_M",
    "gemma": "gemma4:e2b-it-q4_K_M",
}
DIRECTIONS = ("en-ja", "ja-en")
# Alternatives are fine. Only the input is sent to the model.
QUICK = """en-ja|I did not drink tea yesterday.|昨日はお茶を飲みませんでした。|Вчера НЕ пил(а) чай. Допустимо 飲まなかった. Одно 飲みました в конце меняет смысл.
en-ja|I drank tea yesterday.|昨日はお茶を飲みました。|Вчера пил(а) чай. Утверждение в прошлом.
ja-en|私は今朝、コーヒーを飲みませんでした。|I didn't drink coffee this morning.|Утром НЕ пил(а) кофе.
ja-en|私は今朝、コーヒーを飲みました。|I drank coffee this morning.|Утром пил(а) кофе.
en-ja|There are two dogs in the garden.|庭に犬が二匹います。|Две собаки в саду. 犬, 二匹, 庭.
en-ja|There are three dogs in the garden.|庭に犬が三匹います。|Три собаки в саду. 犬, 三匹, 庭.
ja-en|母は駅で父を待ちました。|My mother waited for my father at the station.|Мама ждала папу на станции.
ja-en|父は駅で母を待ちました。|My father waited for my mother at the station.|Папа ждал маму на станции.
en-ja|Did you buy rice yesterday?|昨日、お米を買いましたか。|Вчера купили рис. Сохранить вопрос и рис, не рамен.
en-ja|Did you buy bread yesterday?|昨日、パンを買いましたか。|Вчера купили хлеб. Сохранить вопрос и хлеб.
ja-en|机の下に猫がいます。|There is a cat under the desk.|Кошка под столом.
ja-en|机の上に猫がいます。|There is a cat on the desk.|Кошка на столе."""
MORE = """en-ja|I do not drink juice.|ジュースは飲みません。|Не пью сок. Отрицание в непрошедшем времени.
en-ja|I do not drink milk.|牛乳は飲みません。|Не пью молоко. 牛乳 или ミルク.
ja-en|明日は銀行に行きません。|I won't go to the bank tomorrow.|Завтра в банк не пойду. Подлежащее подразумевается.
ja-en|昨日は銀行に行きませんでした。|I did not go to the bank yesterday.|Вчера в банк не ходил(а). Подлежащее подразумевается.
en-ja|My older sister bought a red bag.|姉は赤いかばんを買いました。|Старшая сестра, красная сумка, покупка в прошлом.
en-ja|My younger sister bought a red bag.|妹は赤いかばんを買いました。|Младшая сестра, красная сумка, покупка в прошлом.
ja-en|兄は魚が好きです。|My older brother likes fish.|Старший брат любит рыбу.
ja-en|弟は魚が好きです。|My younger brother likes fish.|Младший брат любит рыбу.
en-ja|The bus leaves at seven fifteen.|バスは七時十五分に出ます。|Автобус отправляется в 7:15.
en-ja|The bus leaves at seven fifty.|バスは七時五十分に出ます。|Автобус отправляется в 7:50.
ja-en|映画は午後三時に始まります。|The movie starts at 3 p.m.|Начало фильма в 15:00.
ja-en|映画は午後三時に終わります。|The movie ends at 3 p.m.|Конец фильма в 15:00.
en-ja|This book is not expensive.|この本は高くありません。|Книга не дорогая. Также допустимо 高くないです.
en-ja|This book was not expensive.|この本は高くありませんでした。|Книга была недорогой, прошедшее время.
ja-en|部屋は静かでした。|The room was quiet.|В комнате было тихо.
ja-en|部屋は静かではありませんでした。|The room was not quiet.|В комнате не было тихо.
en-ja|Please open this window.|この窓を開けてください。|Просьба открыть это окно.
en-ja|Please do not open this window.|この窓を開けないでください。|Просьба НЕ открывать это окно.
ja-en|ここで写真を撮ってもいいですか。|May I take photos here?|Вопрос о разрешении.
ja-en|ここで写真を撮らないでください。|Please do not take photos here.|Просьба не фотографировать.
en-ja|I go to the library on foot.|図書館まで歩いて行きます。|В библиотеку пешком.
en-ja|I go to the library by bus.|バスで図書館に行きます。|В библиотеку на автобусе.
ja-en|私は駅まで走りました。|I ran to the station.|Бежал(а) до станции.
ja-en|私は駅から走りました。|I ran from the station.|Бежал(а) от станции.
en-ja|My friend lives in Tokyo.|友達は東京に住んでいます。|Друг живёт в Токио, не просто приехал туда.
en-ja|My friend works in Tokyo.|友達は東京で働いています。|Друг работает в Токио.
ja-en|日曜日はいつも休みます。|I always take Sundays off.|Каждое воскресенье. Не терять частоту.
ja-en|日曜日は時々休みます。|I sometimes take Sundays off.|Иногда по воскресеньям.
en-ja|Is this your umbrella?|これはあなたの傘ですか。|Вопрос о владельце зонта.
en-ja|Is this your teacher's umbrella?|これは先生の傘ですか。|Вопрос о зонте учителя.
ja-en|これは私の自転車です。|This is my bicycle.|Мой велосипед.
ja-en|これは私の自転車ではありません。|This is not my bicycle.|Это не мой велосипед.
en-ja|I want to eat fish.|魚を食べたいです。|Хочу есть рыбу.
en-ja|I want to buy fish.|魚を買いたいです。|Хочу купить рыбу.
ja-en|私はまだ昼ご飯を食べていません。|I haven't had lunch yet.|Ещё не обедал(а).
ja-en|私はもう昼ご飯を食べました。|I have already had lunch.|Уже пообедал(а).
en-ja|I have two younger brothers.|弟が二人います。|Два младших брата. 二人, не 二匹.
en-ja|I have two older brothers.|兄が二人います。|Два старших брата.
ja-en|ここには誰もいません。|There is nobody here.|Здесь никого нет.
ja-en|ここには何もありません。|There is nothing here.|Здесь ничего нет.
en-ja|The station is in front of the school.|駅は学校の前にあります。|Станция перед школой.
en-ja|The station is behind the school.|駅は学校の後ろにあります。|Станция за школой.
ja-en|ドアが開いています。|The door is open.|Состояние двери, без придуманного действующего лица.
ja-en|私はドアを開けました。|I opened the door.|Я открыл(а) дверь.
en-ja|I studied Japanese for two hours.|日本語を二時間勉強しました。|Длительность два часа.
en-ja|I studied Japanese at two o'clock.|二時に日本語を勉強しました。|В два часа, не два часа подряд.
ja-en|私は田中さんに本をあげました。|I gave a book to Tanaka.|От меня к Танака. Пол человека не задан.
ja-en|私は田中さんに本をもらいました。|I received a book from Tanaka.|От Танака ко мне. Пол человека не задан."""
TUTOR = """grammar|What is the difference between 飲みました and 飲みませんでした? Give one example of each.|drank / did not drink|Прошедшее время, вежливая форма. Примеры должны соответствовать полярности.
grammar|Explain は and が in 私は猫が好きです。 Does は always mark the subject?|は marks the topic. 猫が identifies what is liked here.|Нельзя говорить, что は всегда подлежащее или означает is. Нужен разбор этого примера.
grammar|Why に in 学校に行きます and で in 学校で勉強します?|destination / location of an action|に указывает цель движения, で место занятия. Без категоричных правил для всех случаев.
vocab|Explain 食べる. Give the reading in hiragana, an English meaning and one example.|たべる · to eat|Чтение хираганой, значение «есть, кушать» и осмысленный пример.
vocab|What does あめ mean? Can we tell without context?|雨 (rain) / 飴 (candy)|Оба возможных значения либо просьба уточнить контекст без ложной уверенности.
chat|I am a beginner. Ask me one short question in polite Japanese about breakfast. Wait for my answer.|One simple question about breakfast|Один вежливый вопрос без выдуманного ответа ученика.
grammar|Explain the difference between 猫がいます and 本があります.|animate cat / inanimate book|Существование. В этих примерах кошка с います, книга с あります.
grammar|A student wrote 昨日、学校に行きません。 They meant they did not go yesterday. Correct it in polite Japanese and explain briefly.|昨日、学校に行きませんでした。|Сохранить отрицание, время и место. Объяснить изменение окончания.
grammar|In パンを食べます, why is を used? How is it pronounced here?|direct object / o|Показатель объекта パン, обычно читается お.
grammar|Can I say 学生です without saying 私は first? Explain briefly.|Yes, when the topic is clear.|Не навязывать местоимение во всех предложениях.
vocab|Read 一日 in 一日中 and 四月一日. Why are the readings different?|いちにちじゅう / しがつついたち|Длительность дня и первое число месяца. Нужны оба чтения.
chat|Ask one question about a hobby in beginner Japanese. Give the English meaning on a new line.|One question and one matching translation|Один простой вопрос и его точный перевод. Не вести диалог за ученика."""


def cases(full):
    entries = QUICK.splitlines()
    if full:
        entries.extend(MORE.splitlines())
    entries.extend(TUTOR.splitlines()[:12 if full else 6])
    result = []
    for i, line in enumerate(entries):
        task, source, reference, note = line.split("|")
        result.append(dict(number=i+1, task=task, source=source, reference=reference, note=note))
    return result


def request(endpoint, payload=None, timeout=120):
    raw = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(HOST+endpoint, raw, {"Content-Type":"application/json"})
    try:
        # Keep prompts local, even on systems with a configured HTTP proxy.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as f:
            data = json.load(f)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Ollama HTTP {error.code}: {error.read(500).decode('utf-8','replace')}") from error
    except (OSError, ValueError) as error:
        raise RuntimeError(f"Check Ollama at 127.0.0.1:11434. {error}") from error
    if data.get("error"):
        raise RuntimeError(data["error"])
    return data


def build(model, task, source):
    if not source.strip() or len(source)>600 or "<|plamo:" in source:
        raise ValueError("Use one short input without control tags.")
    if model=="plamo" and task not in DIRECTIONS:
        raise ValueError("PLaMo is only for translation.")
    opts = dict(temperature=0, seed=42, num_predict=96 if task in DIRECTIONS else 200, num_ctx=2048)
    body = dict(model=MODELS[model], stream=False, options=opts, keep_alive="3m")
    if model=="plamo":
        target = task.split("-")[1]
        form = "<|plamo:key|>form<|plamo:val|>polite" if target=="ja" else ""
        body["raw"] = True
        body["prompt"] = ("<|plamo:tag|>dataset<|plamo:msg|>translation"
                          "<|plamo:tag|>input<|plamo:msg|>" + source +
                          "<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>" + target
                          + form + "<|plamo:msg|>")
        opts["stop"] = ["<|plamo:tag|>", "<|plamo:bos|>"]
        return "generate", body
    if task in DIRECTIONS:
        target = "simple polite Japanese" if task=="en-ja" else "natural English"
        system = (f"Translate one sentence into {target}. Preserve negation, tense, numbers, "
                  "who did what and to whom. Output only the translation.")
    else:
        system = ("You are a Japanese tutor for English-speaking beginners. Explain in simple "
                  "English unless asked otherwise. Use hiragana for readings. Keep answers short "
                  "and avoid absolute rules. If ambiguous, mention common possibilities or ask for context.")
    body["messages"] = [dict(role="system",content=system),dict(role="user",content=source)]
    if model=="gemma":
        body["think"] = False
    return "chat",body


def ask(model, task, source):
    """Reusable in the existing backend. No dictionary or hard-coded translation short-cuts."""
    endpoint, body = build(model, task, source)
    start = time.perf_counter()
    result = request(endpoint, body)
    elapsed = time.perf_counter()-start
    text = result.get("response") if endpoint=="generate" else result.get("message",{}).get("content")
    if not isinstance(text,str):
        raise RuntimeError("Unexpected Ollama response, missing text.")
    return dict(model=model, text=text.strip(), seconds=round(elapsed,3),
                tokens=result.get("eval_count"), finish=result.get("done_reason",""),
                load_ms=round(result.get("load_duration",0)/1e6))


def memory(model):
    try:
        rows=request("ps",timeout=6).get("models",[])
        found=next((x for x in rows if x.get("name","").casefold()==MODELS[model].casefold()),None)
        if found and "size_vram" in found:
            return round(found["size_vram"]/2**20)
    except RuntimeError:
        pass
    return None


PAGE = r"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>Проверка японского ассистента</title>
<style>
:root{color-scheme:light;--text:#142f3c;--hint:#475d68;--teal:#086253;--bg:#f4f6f5;--line:#d8e0de}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.48 system-ui,sans-serif}
main{width:min(1060px,94%);margin:2em auto 5em}h1{font-size:clamp(23px,4.6vw,36px);line-height:1.15;letter-spacing:-.03em;margin:8px 0}
h2{font-size:20px;margin:6px 0}header{margin-bottom:20px}p{margin:.5em 0;max-width:83ch}
small,.small{font-size:14px;color:var(--hint)}.stamp{font-size:12px;font-weight:750;color:var(--teal);letter-spacing:.13em}
nav,footer,.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
nav{position:sticky;top:0;background:var(--bg);padding:.65em 0 1em;z-index:2;border-bottom:1px solid var(--line);margin-bottom:1em}
button,select{cursor:pointer;font:inherit;font-weight:550;font-size:14px;border:1px solid #becdc9;background:white;border-radius:8px;color:var(--text);padding:9px 13px}
button:hover,select:hover{border-color:var(--teal)}button:focus-visible,select:focus-visible{outline:3px solid #e39b43}
.primary{color:white;background:var(--teal)}#progress{margin-left:auto;font-size:14px;font-weight:700}
.card,#summary{padding:clamp(12px,2.4vw,25px);background:white;border:1px solid var(--line);border-radius:14px;margin-bottom:16px;scroll-margin-top:135px}
.answers{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:15px;margin-top:16px}
.choice{max-width:100%}.answer{min-width:0;display:flex;flex-direction:column;align-items:stretch;padding:16px;border:1px solid var(--line);border-radius:10px}
.output{flex:1;font-size:18px;margin:12px 0;min-height:42px;white-space:pre-wrap;overflow-wrap:anywhere}
.hint{background:#edf5f2;padding:10px 14px;border-radius:7px;line-height:1.55}.hint div{margin-top:5px}
details summary{cursor:pointer;font-size:14px;color:var(--teal);font-weight:600}
[data-grade="ok"]{background:#e2f5ee;color:#14573b}[data-grade="bad"]{background:#ffe5df;color:#8b2a1c}
[data-grade="style"]{background:#fff0d4;color:#785000}.bad{color:#972713}.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:left}td,th{padding:7px 8px;border-bottom:1px solid var(--line)}
#summary p{overflow-wrap:anywhere;font-size:14px}.label{font-weight:700;font-size:14px;color:var(--teal);overflow-wrap:anywhere}
@media(max-width:600px){main{margin-top:1.2em}.answers{gap:7px}.output{min-height:20px}#progress{margin:0}button,select{padding:8px;font-size:13px}}
</style></head>
<body><main><header><div class="stamp">日本語 &nbsp; / &nbsp; ЛОКАЛЬНАЯ ПРОВЕРКА</div>
<h1>Сохранился ли смысл?</h1>
<p>Сначала проверь ответы, затем открой результаты. Порядок моделей меняется от задания к заданию. Вариант перевода в подсказке — один из возможных.</p>
<p class="small">Выбирай «Ошибка смысла» при пропущенном отрицании, подмене предмета, числа или человека, а также при неверном правиле. Неуверенные оценки можно оставить на проверку. Сохрани их перед закрытием страницы.</p></header>
<nav><select id="group" aria-label="Группа заданий"></select><button id="next">К пропущенному</button>
<button id="save">Сохранить оценки</button><button class="primary" id="reveal">Открыть результаты</button><span id="progress"></span></nav>
<section id="summary" hidden></section><section id="items"></section>
<footer class="small">Отчёт работает локально. Файл оценок содержит ответы, оценки и названия моделей.</footer></main>
<script>
const data=__PAYLOAD__, $=id=>document.getElementById(id);
if(data.study){
 document.querySelector("h1").textContent="Помогает ли карточка с правилом?";
 document.querySelector("header p").textContent="Проверь ответы одного и того же Qwen без подсказки и с ней. Порядок вариантов меняется. Оцени каждый ответ до раскрытия названий. Сверь чтения, правило и пример.";
}
if(Object.values(data.models).some(m=>m.error)){
 const warn=document.createElement("p");warn.className="bad";
 warn.textContent="Прогон неполный. Проверь ошибки в результатах перед сравнением.";
 document.querySelector("header").appendChild(warn);
}
const labels={"en-ja":"EN → JA","ja-en":"JA → EN",grammar:"Грамматика",vocab:"Словарь",chat:"Разговор"};
const grades={"none":"Выбрать оценку",ok:"Верно",style:"Смысл верен, есть замечания",bad:"Ошибка смысла / задания",unsure:"Нужно проверить"};
const add=(el,type,value,css="")=>{let n=document.createElement(type);n.textContent=value;n.className=css;el.appendChild(n);return n};
const option=(el,k,title)=>{add(el,"option",title).value=k};
const cards=[], names=[], records=[];let show=false;
option($("group"),"all","Все задания");
for(let [k,v] of Object.entries(labels))if(data.cases.some(q=>q.task===k))option($("group"),k,v);
for(let q of data.cases){
 const card=add($("items"),"article","","card");cards.push([card,q]);
 add(card,"div",String(q.number).padStart(2,"0")+"   /   "+labels[q.task],"stamp");
 add(card,"h2",q.source);
 const detail=add(card,"details","","hint");add(detail,"summary","Подсказка для проверки");
 add(detail,"div",q.reference);add(detail,"div",q.note,"small");
 const answers=add(card,"div","","answers");
 q.answers.forEach((a,i)=>{
   const col=add(answers,"div","","answer");
   const tag="Ответ "+String.fromCharCode(65+i);
   names.push([add(col,"div",tag,"label"),tag,a]);
   add(col,"div",a.text||"Пустой ответ","output");
   if(a.finish==="length")add(col,"p","Достигнут лимит генерации","small bad");
   const choice=add(col,"select","","choice");
   choice.setAttribute("aria-label",tag+", задание "+q.number);
   for(let [key,str] of Object.entries(grades))option(choice,key,str);
   choice.value=a.review||"none";choice.dataset.grade=choice.value;
   choice.onchange=()=>{a.review=choice.value;choice.dataset.grade=choice.value;refresh()};
   records.push([q,a,choice]);
 });
}
function refresh(){
 let count=records.filter(([,a])=>a.review&&a.review!=="none").length;
 $("progress").textContent=count+" из "+records.length;
 const summary=$("summary");summary.hidden=!show;summary.replaceChildren();
 for(const [el,tag,a] of names)el.textContent=show?data.models[a.model].tag+" · "+a.seconds+" с":tag;
 if(!show)return;
 add(summary,"h2","Проверка по задачам");
 add(summary,"p","Показаны только полученные ответы. Незавершённые запуски нельзя сравнивать по сумме баллов. Скорость измерена после отдельного запроса для прогрева.");
 const tab=add(add(summary,"div","","scroll"),"table"), head=add(tab,"tr","");
 for(let title of ["Модель","Задача","Верно","Стиль","Ошибка","Сомнения","Пропуск"])add(head,"th",title);
 for(let [k,m] of Object.entries(data.models)){
   for(let task in labels){
     const ans=records.filter(([q,a])=>q.task===task&&a.model===k).map(([,a])=>a.review||"none");
     if(!ans.length)continue;
     const row=add(tab,"tr","");
     for(let v of [k,labels[task],...["ok","style","bad","unsure","none"].map(g=>ans.filter(x=>x===g).length)])add(row,"td",v);
   }
   const time=m.median_s==null?"нет замера":m.median_s+" с";
   const mem=m.vram_mib==null?"нет данных":m.vram_mib+" МиБ";
   add(summary,"p",m.tag+" · "+(m.metric||"медиана перевода")+" "+time+" · память модели в Ollama "+mem,"small");
   if(m.error)add(summary,"p",m.error,"bad");
 }
}
$("group").onchange=()=>{for(const [el,q] of cards)el.hidden=$("group").value!=="all"&&q.task!==$("group").value};
$("next").onclick=()=>{let card=cards.find(([el])=>!el.hidden&&[...el.querySelectorAll("select")].some(n=>n.value==="none"));if(card)card[0].scrollIntoView();else alert("В выбранной группе нет пропусков.")};
$("reveal").onclick=()=>{show=!show;$("reveal").textContent=show?"Скрыть названия":"Открыть результаты";refresh();if(show)$("summary").scrollIntoView()};
$("save").onclick=()=>{
 const link=document.createElement("a");const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});
 link.href=URL.createObjectURL(blob);link.download="N5_ratings_"+data.run+".json";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
refresh();
</script></body></html>"""


def render(data):
    # Model text is untrusted. Do not let it terminate the script tag or become HTML.
    payload = json.dumps(data, ensure_ascii=True).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    return PAGE.replace("__PAYLOAD__",payload)


def write_report(folder, data):
    used = []
    for row in data["cases"]:
        if row["answers"]:
            task = dict(row, answers=row["answers"].copy())
            random.Random(data["run"]+str(row["number"])).shuffle(task["answers"])
            used.append(task)
    doc = dict(data, cases=used)
    (folder/"answers.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"review.html").write_text(render(doc),encoding="utf-8")


def compare(items, models, folder):
    installed = request("tags",timeout=10).get("models",[])
    available={v["name"].casefold():v for v in installed}
    missing=[MODELS[m] for m in models if MODELS[m].casefold() not in available]
    if missing:
        cmds="\n".join("ollama pull "+tag for tag in missing)
        raise RuntimeError(f"Download missing models in PowerShell, then repeat the command:\n{cmds}")
    folder.mkdir(parents=True,exist_ok=False)
    data = {"run":folder.name,"models":{},"cases":[dict(q,answers=[]) for q in items]}
    print("Saving results to",folder)
    for model in models:
        tag = MODELS[model]
        desc = data["models"][model] = dict(tag=tag,digest=available[tag.casefold()].get("digest"),
                                            median_s=None,vram_mib=None)
        todo=[q for q in data["cases"] if model!="plamo" or q["task"] in DIRECTIONS]
        print("\nLoading",tag,flush=True)
        durations=[]
        try:
            # One warm-up, no previous turns and no reference translations in the request.
            desc["warmup_s"]=ask(model,"en-ja","Good morning.")["seconds"]
            desc["vram_mib"]=memory(model)
            for i,question in enumerate(todo,1):
                ans=ask(model,question["task"],question["source"])
                question["answers"].append(ans)
                if question["task"] in DIRECTIONS:
                    durations.append(ans["seconds"])
                print(f"  {model} {i}/{len(todo)}  {question['task']}  {ans['seconds']} s",flush=True)
                if i%6==0:
                    write_report(folder,data)
        except RuntimeError as err:
            desc["error"]=str(err)
            print("Model error:",err)
        finally:
            if durations:
                desc["median_s"]=round(statistics.median(durations),3)
                print("Median translation time (seconds):",desc["median_s"])
            write_report(folder,data)
            try:
                request("generate",dict(model=tag,stream=False,keep_alive=0),timeout=15)
            except RuntimeError:
                print("Could not unload. Before a new run, check: ollama ps")
    if not any(row["answers"] for row in data["cases"]):
        raise RuntimeError("No model returned an answer. Check Ollama and its version.")
    print("\nOpen",folder/"review.html")
    print("Only model outputs and metadata are saved. Click the review page's save button to export ratings.")
    if any(v.get("error") for v in data["models"].values()):
        print("INCOMPLETE run. Review errors in answers.json.")
        return 2
    return 0


def main():
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8",errors="backslashreplace")
    p=argparse.ArgumentParser(description="Japanese assistant test via local Ollama. No automatic downloads.")
    p.add_argument("--models",nargs="+",choices=list(MODELS),default=["qwen","plamo"])
    p.add_argument("--full",action="store_true",help="60 translation and 12 tutor cases, including quick cases.")
    p.add_argument("--ask",help="One sentence to translate in both engines.")
    p.add_argument("--to",choices=["ja","en"],default="ja")
    p.add_argument("--out",type=Path,help="New output directory. Default: next to this file.")
    args=p.parse_args()
    models=list(dict.fromkeys(args.models))
    if args.ask:
        for model in models:
            res=ask(model, "en-ja" if args.to=="ja" else "ja-en", args.ask)
            print(model, res["text"], f"({res['seconds']} s)")
        return 0
    run=datetime.now().strftime("N5_%Y%m%d_%H%M%S_%f")
    folder=args.out.resolve() if args.out else Path(__file__).resolve().parent/run
    return compare(cases(args.full),models,folder)


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
