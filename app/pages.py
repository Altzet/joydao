"""SEO-страницы сайта: отдельная страница под каждую группу поисковых запросов.

/uchastok — «планировщик участка онлайн, 3D» (раздел «Мой участок»);
/esli-to  — «план если — то, как достичь цели» (на чём держится «Удиви себя»);
/ot-avtora — письмо автора «Почему появился JoyDAO»;
/manifest — манифест JoyDAO (ссылка в меню сайта); /rules — свод правил JoyDAO (app/rules.py), отдельно с 30.11.
Текст здесь, в коде; меняется вместе с приложением. Картинки — static/img (снимки экрана приложения).
"""
import html
import json
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from . import config, landing

IMG = Path(__file__).resolve().parent.parent / "static" / "img"
CSS = """.gen{display:grid;gap:8px;max-width:640px;margin:8px 0 32px;padding:22px;border-radius:18px;background:rgba(255,250,241,.8);box-shadow:inset 0 0 0 1px var(--line)}.gen h2{margin:0 0 6px}.gen label{font-weight:600;font-size:15px;margin-top:6px}.gen summary{cursor:pointer;color:var(--acc);font-weight:600}.gen details[open]{display:grid;gap:8px}.gen input,.gen select{font:inherit;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:#fff;width:100%}.gch{display:flex;flex-wrap:wrap;gap:6px}.gch button{font:inherit;font-size:14px;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:#fff;cursor:pointer}.gout{margin-top:8px;padding:14px;border-radius:12px;background:#fff;box-shadow:inset 0 0 0 1px var(--line)}.gout p{margin:.2em 0}.gen .acts{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0 0}.gen .btn.g{border:0;cursor:pointer;background:rgba(255,250,241,.75);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}main.r{max-width:1200px;margin:0 auto;padding:40px clamp(20px,4vw,64px) 80px}main.r h1{font-size:2.2rem;line-height:1.15;margin:.2em 0 .4em}
main.r h2{font-size:1.4rem;margin:2em 0 .6em}main.r p,main.r li{font-size:17px;line-height:1.6}main.r .lead{font-size:19px;color:var(--muted)}
main.r figure{margin:1.6em 0}main.r figure img{width:100%;height:auto;border-radius:14px;border:1px solid var(--line)}
main.r figcaption{color:var(--muted);font-size:14px;margin-top:6px}main.r .two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:640px){main.r .two{grid-template-columns:1fr}}main.r table{border-collapse:collapse;width:100%;font-size:15px}
main.r td,main.r th{border-bottom:1px solid var(--line);padding:8px 10px 8px 0;text-align:left;vertical-align:top}
main.r .go{display:inline-block;margin:1.4em 0 .4em}main.r .demo3d img{display:block;width:100%;max-width:760px;height:auto;margin:0 auto}main.r .src{color:var(--muted);font-size:14px}main.r .src li{font-size:14px}"""

# пример участка в 3D (01.12): снимок макета ведёт в /nunu?demo — крутить, приближать, менять время года, без входа.
# Стоит вне body, чтобы правки текста в админке его не убирали.
DEMO3D = """<a class="demo3d" href="/nunu?demo"><img src="/img/uchastok-maket.webp" alt="Пример участка в 3D: дом, дорожки из плитки, пруд в камнях, грядки, теплицы, клумбы и деревья" width="1260" height="1120"></a>
<p style="text-align:center"><span style="display:flex;flex-wrap:wrap;justify-content:center;gap:12px;margin-bottom:10px"><a class="btn" href="/nunu?demo">Открыть пример в 3D</a><a class="btn" href="/nunu?startapp=plot">Нарисовать свой участок</a></span><span class="src">Пример можно покрутить, приблизить, выбрать время года и пройтись по дорожкам. Свой участок рисуется сразу, без входа; чтобы сохранить его, войдите через Telegram.</span></p>"""

# гость (02.12): свой план «если — то» составляется сразу, без входа — дверь «Сад намерений» (/sad), семя хранится в браузере
PLAN = """<section class="gen" id="plan" aria-labelledby="genh"><h2 id="genh">Составь свой план за минуту</h2>
<label for="g-what">Что хочешь делать?</label><input id="g-what" maxlength="120" placeholder="Например: гулять по вечерам">
<label for="g-when">Когда и где? Ситуация, которая будет сигналом</label><input id="g-when" maxlength="80" placeholder="Например: приду домой после работы">
<label for="g-obs">Что может помешать?</label><div class="gch" id="g-chips"></div><input id="g-obs" maxlength="80" placeholder="Своя помеха">
<label for="g-act">Если помешает, что ты сделаешь?</label><input id="g-act" maxlength="100" placeholder="Например: сделаю хотя бы 5 минут">
<div class="gout" id="g-out" aria-live="polite"></div>
<p class="acts"><a class="btn" id="g-go" href="/nunu?to=week">Посадить в саду намерений</a><button type="button" class="btn g" id="g-copy">Скопировать план</button></p>
<p class="src">Первый план сажается сразу, без входа. Чтобы сохранить его и получать напоминания, войдите через Telegram.</p></section>
<script>(function(){var $=function(i){return document.getElementById(i)},chips=["Устану","Забуду","Испортится погода","Мало времени","Захочется отложить"];$("g-chips").innerHTML=chips.map(function(c){return '<button type="button">'+c+'</button>'}).join("");
 $("g-chips").onclick=function(e){var b=e.target.closest("button");if(!b)return;$("g-obs").value=b.textContent;upd()};
 var lc=function(x){return x?x[0].toLowerCase()+x.slice(1):x},v=function(i){return $(i).value.trim().replace(/[.!]$/,"")};
 function text(){var w=v("g-what"),t=v("g-when"),o=v("g-obs"),a=v("g-act"),L=[];if(w)L.push("Цель: "+w+".");if(w&&t)L.push("Если "+lc(t)+", то: "+lc(w)+".");if(o&&a)L.push("Если "+lc(o)+", то: "+lc(a)+".");return L}
 function upd(){var L=text();$("g-out").innerHTML=L.length?L.map(function(x){return "<p>"+x.replace(/[&<>]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;"}[c]})+"</p>"}).join(""):"<p class='src'>Здесь появится твой план</p>";
  var w=v("g-what"),t=v("g-when"),q=new URLSearchParams({to:"week"});if(w)q.set("what",t?w+", когда "+lc(t):w);if(v("g-obs"))q.set("obs",v("g-obs"));if(v("g-act"))q.set("act",v("g-act"));$("g-go").href="/nunu?"+q}
 document.querySelectorAll(".gen input").forEach(function(i){i.oninput=upd});
 $("g-copy").onclick=function(){var t=text().join("\\n");if(!t)return;var done=function(){$("g-copy").textContent="Скопировано"};
  if(navigator.clipboard)navigator.clipboard.writeText(t).then(done,function(){});};upd()})()</script>"""

CHECK = """<section class="gen" id="check" aria-labelledby="sch"><h2 id="sch">Проверь свой график</h2>
<label for="s-reg">Область</label><select id="s-reg"><option value="">Выбери область</option></select>
<label for="s-grp">Очередь</label><select id="s-grp" disabled><option value="">Выбери очередь</option></select>
<details id="s-adr" hidden><summary>Найти очередь по адресу</summary><input id="s-q" maxlength="40" autocomplete="off">
<div class="gch" id="s-list"></div><p class="src" id="s-msg"></p></details>
<a class="src" id="s-site" target="_blank" rel="noopener" hidden>Очередь на сайте облэнерго</a>
<div class="gout" id="s-out" aria-live="polite"></div>
<p class="acts"><a class="btn" href="https://t.me/JOYDAO_bot?start=svet">💡 Предупреждать в Telegram</a></p>
<p class="src">График открыт всем без входа. Предупреждения за 30 и 10 минут присылает наш бот в Telegram.</p></section>
<script>(function(){var $=function(i){return document.getElementById(i)},K="jd-svet",S={};try{S=JSON.parse(localStorage.getItem(K)||"{}")}catch(e){}
 var E=function(x){return String(x).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})};
 var opt=function(v,t,on){return '<option value="'+E(v)+'"'+(on?" selected":"")+">"+E(t)+"</option>"};
 function show(){var r=$("s-reg").value,g=$("s-grp").value;try{localStorage.setItem(K,JSON.stringify({reg:r,grp:g}))}catch(e){}
  if(!r){$("s-grp").disabled=true;$("s-site").hidden=$("s-adr").hidden=true;$("s-out").innerHTML="";return}
  get({reg:r,grp:g}).then(function(d){$("s-grp").disabled=false;
   $("s-grp").innerHTML=opt("","Выбери очередь",!g)+(d.groups.indexOf(g)<0&&g?[g]:[]).concat(d.groups).map(function(x){return opt(x,x,x===g)}).join("");
   $("s-site").href=d.site;$("s-site").hidden=false;if(A.reg!==r){A={reg:r,mode:d.addr};step(d.addr)}$("s-adr").hidden=!d.addr;
   $("s-out").innerHTML=d.days?d.days.map(function(x){return "<p>"+E(x)+"</p>"}).join("")+"<p><a href='/svet/"+E(r)+"/"+E(g)+"'>Полоса дня и график на завтра →</a></p>":"<p class='src'>Здесь появится график твоей очереди</p>"})}
 get({}).then(function(d){$("s-reg").innerHTML+=d.regs.map(function(x){return opt(x[0],x[1],x[0]===S.reg)}).join("");
  if(S.reg){$("s-grp").innerHTML=opt(S.grp||"",S.grp||"Выбери очередь",1);show()}});
 var A={},PH={city:"Город или село",street:"Улица, например Хрещатик",house:"Дом, например 12А"},tm;
 function msg(t){$("s-msg").textContent=t}
 function step(st){A.st=st;$("s-q").value="";$("s-q").placeholder=PH[st]||"";$("s-list").innerHTML="";msg("")}
 function addr(q,f){return get(Object.assign({reg:A.reg,step:A.st,q:q},f?{full:1}:{},A.cid?{cid:A.cid,city:A.city}:{},A.sid?{sid:A.sid}:{})).catch(function(){return {err:1}})}
 function pick(g){if(!g)return msg(A.st==="house"?"Такой дом пока не нашёл. Напиши номер ещё раз, например 12 или 12А":"Пока не нашёл. Напиши часть названия");
  if(![].some.call($("s-grp").options,function(o){return o.value===g}))$("s-grp").innerHTML+=opt(g,g);$("s-grp").value=g;show();
  $("s-adr").open=false;step(A.mode);A.cid=A.sid="";msg("")}
 $("s-q").oninput=function(){clearTimeout(tm);var q=this.value.trim();if(q.length<(A.st==="house"?1:2))return;
  tm=setTimeout(function s(f){addr(q,f).then(function(d){if(d.err)return msg("Поиск по адресу сейчас отдыхает. Выбери очередь сам 👇");
   if("grp" in d)return pick(d.grp);if(!d.list.length&&A.st==="street"&&!f&&$("s-q").value.trim()===q)return tm=setTimeout(s,1500,1);if(!d.list.length)return msg(A.st==="house"?"Такой дом пока не нашёл. Напиши номер ещё раз, например 12 или 12А":A.st==="street"?"Такую улицу пока не нашёл. Если её переименовали, напиши старое название: облэнерго часто знает только его":"Пока не нашёл. Напиши часть названия");
   msg("");$("s-list").innerHTML=d.list.map(function(x){return '<button type="button" data-id="'+E(x[0])+'">'+E(x[1])+"</button>"}).join("")})},400)};
 $("s-list").onclick=function(e){var b=e.target.closest("button");if(!b)return;var id=b.dataset.id;
  if(A.st==="city"){A.cid=id;A.city=b.textContent.replace(/ \(.*$/,"");step("street")}else if(A.st==="street"){A.sid=id;step("house")}
  else{A.st="group";addr(id).then(function(d){A.st="house";d.err?msg("Поиск по адресу сейчас отдыхает. Выбери очередь сам 👇"):pick(d.grp)})}};
 function get(q){return fetch((q.step?"/svet/addr?":"/svet/api?")+new URLSearchParams(q)).then(function(r){return r.json()})}
 $("s-reg").onchange=function(){$("s-grp").value="";show()};$("s-grp").onchange=show;setInterval(function(){$("s-reg").value&&show()},300000)})()</script>"""

PAGES = {
    "uchastok": {
        "title": "Планировщик дачного участка онлайн — чертёж и 3D в Telegram · JoyDAO",
        "desc": "Нарисуйте схему дачного участка в метрах, расставьте дом, грядки, теплицу и деревья, посмотрите тени по часам и пройдитесь по участку в 3D. Прямо в Telegram, без установки.",
        "h1": "Планировщик дачного участка онлайн: чертёж в метрах и прогулка в 3D",
        "img": "/img/uchastok-3d2.webp",
        "body": """<p class="lead">«Мой участок» — планировщик дачного участка внутри Telegram. Ничего не нужно устанавливать: открываете бота, задаёте размеры участка и расставляете постройки, грядки и деревья. Потом можно пройтись по участку в 3D и посмотреть, где будет тень в разное время дня.</p>
<div class="two"><figure><img src="/img/uchastok-plan2.webp" alt="Схема дачного участка в метрах: дом, огород, грядки, теплицы, пруд, дорожки, деревья" width="750" height="885" loading="lazy"><figcaption>Чертёж участка в метрах</figcaption></figure>
<figure><img src="/img/uchastok-3d2.webp" alt="Прогулка по участку в 3D: дорожка из плитки, клумбы, пруд, дом и беседка" width="684" height="740" loading="lazy"><figcaption>Тот же участок в 3D</figcaption></figure></div>
<h2>Что умеет планировщик</h2>
<table><tr><th>Задача</th><th>Как это сделано</th></tr>
<tr><td>Схема участка с реальными размерами</td><td>Участок любой формы: число углов, длины сторон и диагоналей в метрах. Сетка 1 м, компас, масштабная линейка, рулетка для замеров.</td></tr>
<tr><td>Расставить постройки и посадки</td><td>Около 30 видов объектов: дом, сарай, мастерская, теплица, беседка, навес, гараж, грядки и тёплые грядки, плодовые деревья, кусты, колодец, септик, забор, дорожки. Можно добавить своё.</td></tr>
<tr><td>Посмотреть в объёме</td><td>Прогулка по участку от первого лица. У построек задаются этажи, мансарда, крыша (двускатная, вальмовая, односкатная, арка, купол), стены или только каркас, окна и двери.</td></tr>
<tr><td>Тени и солнце</td><td>Солнце и тени по сезону и часу — видно, где будет светло для грядок и теплицы, а где тень для отдыха.</td></tr>
<tr><td>Привязка к местности</td><td>Спутниковый снимок под чертежом и уклон участка по открытым данным рельефа.</td></tr>
<tr><td>Не потерять</td><td>Всё хранится в вашем аккаунте и открывается с любого устройства, где есть Telegram.</td></tr></table>
<h2>Как спланировать участок за вечер</h2>
<ol><li><b>Задайте форму.</b> Число углов и длины сторон — по документам или рулеткой. Для неровного участка добавьте диагонали.</li>
<li><b>Поставьте то, что уже есть:</b> дом, колодец, деревья, забор. Положение задаётся двумя отступами от сторон — как при замере в жизни.</li>
<li><b>Посмотрите тени.</b> Передвиньте время суток и сезон: где солнце, туда — грядки и теплица.</li>
<li><b>Добавьте задуманное</b> и пройдитесь по участку в 3D. Неудачное место видно сразу, пока ничего не построено.</li>
<li><b>Посадите намерение.</b> Долгое нажатие на карту → «🌱 Намерение сюда» — и дело («поставить теплицу», «разбить грядки») появится ростком в этом месте и напомнит о себе.</li></ol>
<h2>Чем отличается от программ ландшафтного дизайна</h2>
<p>Это не профессиональный редактор с библиотекой тысяч растений и сметой. Это быстрый чертёж своего участка, который всегда в телефоне, плюс план дел прямо на карте. Друзья, с которыми у вас мост, могут прийти в гости на участок — посмотреть карту и 3D, оставить совет у объекта или предложить общее дело.</p>""",
        "faq": [("Нужно ли что-то устанавливать?", "Нет. Планировщик работает внутри Telegram."),
                ("Можно ли нарисовать участок неправильной формы?", "Да. Задаётся любое число углов, длины сторон и диагонали; постройки тоже могут быть круглыми или многоугольными."),
                ("Видно ли тени от построек и деревьев?", "Да, по сезону и часу — на карте и в 3D."),
                ("Кто видит мой участок?", "Только вы. Друзья с мостом могут зайти в гости, пока вы не закрыли участок в настройках.")],
    },
    "esli-to": {
        "title": "План «если — то»: как довести цель до дела — метод Голлвитцера · JoyDAO",
        "desc": "Что такое план «если — то» (реализационные намерения), почему он помогает доводить цели до конца, как его составить и примеры. На этом методе построено приложение JoyDAO.",
        "h1": "План «если — то»: как довести цель до дела",
        "img": "/img/og-joydao2.jpg",
        "body": """<p class="lead">Большинство целей срываются не потому, что человек не хочет, а потому что в нужный момент он забывает, отвлекается или находит причину отложить. План «если — то» заранее связывает конкретную ситуацию с конкретным действием — и в этой ситуации действие запускается почти само.</p>
<h2>Что это такое</h2>
<p>Психолог Питер Голлвитцер назвал такие планы <b>реализационными намерениями</b> (implementation intentions). Формула простая: <b>«Если наступит ситуация X, то я сделаю Y»</b>. Цель отвечает на вопрос «чего я хочу», а план «если — то» — на вопросы «когда, где и как я это сделаю».</p>
<h2>Почему это работает</h2>
<p>Когда ситуация заранее связана с действием, мозгу не нужно в моменте вспоминать о цели и заново решать — ситуация сама служит сигналом. Метаанализ Голлвитцера и Ширана 2006 года объединил 94 независимых исследования: у тех, кто составлял такие планы, цели достигались заметно чаще — эффект средней-большой силы (d ≈ 0,65).</p>
<p>Ещё сильнее метод работает вместе с вопросом «что мне может помешать?». Сначала представить желаемое, потом честно назвать главную помеху — и уже под неё составить «если — то». Этот подход исследовала Габриэле Эттинген (методика WOOP).</p>
<h2>Как составить свой план</h2>
<ol><li><b>Цель.</b> Одна, своими словами: «каждый день гулять 30 минут».</li>
<li><b>Помеха.</b> Что обычно мешает: «прихожу уставший и сажусь в телефон».</li>
<li><b>Если — то.</b> Ситуация помехи + действие: «Если я пришёл домой и потянулся к телефону, то сразу надеваю кроссовки и выхожу на 10 минут».</li>
<li><b>Проверка.</b> Ситуация должна быть узнаваемой (время, место, событие), действие — маленьким и конкретным.</li></ol>
<h2>Примеры</h2>
<table><tr><th>Цель</th><th>Если…</th><th>…то</th></tr>
<tr><td>Читать больше</td><td>Если я лёг в кровать</td><td>то читаю 5 страниц до телефона</td></tr>
<tr><td>Пить воду</td><td>Если я налил себе кофе</td><td>то сначала выпиваю стакан воды</td></tr>
<tr><td>Не срываться в споре</td><td>Если чувствую, что повышаю голос</td><td>то делаю вдох и спрашиваю «что ты имеешь в виду?»</td></tr>
<tr><td>Довести огород</td><td>Если в выходные сухо и тепло</td><td>то первым делом вскапываю одну грядку</td></tr></table>
<h2>Как это устроено в JoyDAO</h2>
<p>В приложении большая цель — это семя, которое вы сажаете. Каждую неделю — одно дело к ней в форме «если помеха — то действие», с напоминанием в выбранный день и час. Сделали — отмечаете «Так и сделал», и в саду вырастает растение. Не получилось — ничего не сгорает: можно отметить «сделал иначе» и посадить новое. Дело можно привязать к месту на карте своего участка и к погоде: бот напомнит, когда выдастся подходящий день.</p>
<p class="src"><b>Источники:</b></p><ul class="src">
<li><a href="https://www.socmot.uni-konstanz.de/sites/default/files/99_Gollwitzer_Implementation_Intentions.pdf" rel="nofollow noopener">Gollwitzer P. M. (1999). Implementation intentions: Strong effects of simple plans. American Psychologist, 54(7).</a></li>
<li><a href="https://doi.org/10.1016/S0065-2601(06)38002-1" rel="nofollow noopener">Gollwitzer P. M., Sheeran P. (2006). Implementation intentions and goal achievement: A meta-analysis of effects and processes. Advances in Experimental Social Psychology, 38.</a></li>
<li><a href="https://woopmylife.org/" rel="nofollow noopener">Oettingen G. — WOOP (мысленное противопоставление + «если — то»).</a></li></ul>""",
        "faq": [("Чем «если — то» отличается от обычного плана?", "Обычный план говорит, что сделать. «Если — то» говорит, в какой момент: действие привязано к узнаваемой ситуации, поэтому реже забывается."),
                ("Сколько планов «если — то» составлять?", "Лучше один-два на цель. Много планов сразу размывают внимание."),
                ("Что делать, если план не сработал?", "Это сигнал, что ситуация или действие выбраны неудачно. Поменяйте одно из них — без самокритики.")],
    },
    "manifest": {
        "title": "Манифест JoyDAO — ценность, которую создают люди",
        "desc": "JoyDAO — ДАО с истинными ценностями на пути к ресурсо-ориентированной экономике. Мы за честную меру ценности: время, руки, умения, урожай и доверие. Делимся ими с теми, кому доверяем.",
        "h1": "Манифест JoyDAO",
        "img": "/img/og-joydao2.jpg",
        "body": """<p class="lead">JoyDAO — это ДАО, сообщество людей, которые решают вместе и держатся на истинных ценностях: доверии, честном труде и том, что вырастил(а) своими руками.</p>
<p>Нас объединяет простое дело: делиться тем, что у нас есть в избытке, с теми, кому мы доверяем. Урожаем, вещами, умениями, временем.</p>
<h2>Из дефицита — в изобилие</h2>
<p>Деньги появились как уговор между людьми: я сделал полезное для тебя, ты — для меня. Хорошая идея, но со временем она превратилась в ограничитель.</p>
<p>Сегодня деньги решают, что нам доступно. Поле готово дать урожай, мастер готов строить, учитель — учить, а дело ждёт, пока на него найдутся деньги. Земля, руки и знания есть, а возможность зависит от цифры на счёте. Так устроена система дефицита: ценность держится на нехватке.</p>
<p>Мы смотрим на то, что есть на самом деле: земля, вода, энергия солнца, знания, умения и время людей. Если честно всё это посчитать, становится видно, что хватает на всех. Так работает ресурсо-ориентированная экономика: решения принимают по реальным ресурсам и данным, а тяжёлую и скучную работу берут на себя технологии.</p>
<p>Путь к изобилию начинается рядом с домом. Сосед делится урожаем с соседом, умение мастера помогает всей улице, одна дрель служит десятку семей. Каждый обмен и каждое общее дело укрепляют доверие, а доверие и есть главная мера ценности в JoyDAO.</p>
<p>Шаг за шагом мы строим жизнь, где возможности человека зависят от его желания, знаний и доверия людей вокруг.</p>
<h2>Что для нас ценность</h2>
<p>Ценно то, что создают люди.</p>
<ul><li><b>Время.</b> Час жизни одного человека равен часу жизни другого. Поэтому у нас можно меняться часами.</li>
<li><b>То, что выросло и сделано руками.</b> Урожай, хлеб, починенная вещь, саженец.</li>
<li><b>Умения.</b> То, что ты знаешь и можешь передать.</li>
<li><b>Избыток.</b> То, чего у одного много, становится радостью для другого.</li>
<li><b>Доверие.</b> Оно растёт понемногу, из сдержанных слов и сделанных вместе дел. Оно и есть настоящее обеспечение любого обмена. В JoyDAO доверие видно: у каждого ступень и счёт выполненных дел, поэтому с новым человеком можно договориться спокойно.</li></ul>
<p>Ценность вещи определяют два человека, которые ею меняются.</p>
<h2>Как это устроено</h2>
<p>У каждого из нас свой остров. Между островами мы строим мосты доверия — в игре «Взаимопонимание», отвечая на вопросы друг друга и делая общие дела. Каждое общее дело добавляет мосту доски, и он растёт постепенно, как настоящая дружба.</p>
<p>Когда доверие есть, есть и с кем делиться. Обмен идёт кругами, от близких к дальним:</p>
<ol><li>Сначала — те, с кем у тебя уже есть мост.</li>
<li>Потом — друзья друзей.</li>
<li>Потом — все, кто пришёл с тем же намерением.</li></ol>
<p>Делиться можно тремя способами: <b>дарю</b>, <b>меняю</b>, <b>часами</b>.</p>
<p>Обмен между друзьями — это всегда общее дело. Он достраивает мост: каждый честный обмен добавляет ему доски. Так ценность остаётся между людьми.</p>
<p><a href="/obmen">Обмен</a> · <a href="/nunu">Игра «Взаимопонимание»</a></p>
<h2>Куда мы идём</h2>
<p>Наша цель — ресурсо-ориентированная экономика (РОЭ), по духу идей, которые развивал Жак Фреско, но по-своему. В ней ценность меряют реальными ресурсами: что есть, сколько, где и кому нужно. Решения принимают по данным и научному методу.</p>
<p>Начинаем с малого: с урожая своего участка и обмена с друзьями по мостам. Дальше — общая база, к которой подключаются сообщества, готовые делиться запасами и своей продукцией.</p>
<h2>На чём стоит наше ДАО</h2>
<ol><li><b>Решения — на науке.</b> Лучший ответ рождается из проверки: большинство может ошибаться так же, как один человек. Поэтому при любом решении мы опираемся на научный подход: исследования, данные, проверку. Где опоры пока мало, честно пишем «гипотеза» и проверяем её. Так уже устроена игра «Взаимопонимание»: мосты, вопросы и планы «если — то» взяты из исследований. Новые решения мы будем строить так же.</li>
<li><b>Всё открыто.</b> Код лежит в открытом доступе (<a href="https://github.com/Altzet/joydao">github.com/Altzet/joydao</a>, AGPL-3.0). Каждый может проверить, как устроены мосты и обмен.</li>
<li><b>Доверие впереди сделки.</b> Сначала мост, потом обмен. Мы строим сообщество знакомых людей. Каждый выполненный уговор прибавляет человеку доверия, сорванный по его причине — убавляет. Отмечают оба, правила подсчёта открыты в <a href="/rules#doverie">своде правил</a>.</li>
<li><b>Ценность создают дела.</b> Доски моста появляются только из настоящих дел.</li>
<li><b>Каждый ценен.</b> Мы видим в людях людей, без делений на богатых и бедных. Ступень доверия показывает опыт общих дел, а ценен каждый. У каждого есть что дать.</li>
<li><b>Деньги — инструмент.</b> Когда деньги снова станут честной мерой труда, мы им обрадуемся. А пока мы мерим ценность тем, что создано по-настоящему.</li></ol>
<h2>Что можно сделать сегодня</h2>
<p>Новую меру ценности строят люди, по одному мосту за раз.</p>
<ul><li>Позови друга в JoyDAO и положите первые доски моста.</li>
<li>Сделай с другом одно общее дело и отметьте вместе «Получилось» — так начинается твоё доверие.</li>
<li>Посмотри, что у тебя есть в избытке, и предложи это в <a href="/obmen">обмене</a>.</li>
<li>Предложи свою ситуацию или правило — и голосуй за чужие в канале <a href="https://t.me/joydao">@joydao</a>.</li>
<li>Приходи в клуб <a href="https://t.me/joydao_club">@joydao_club</a> — там мы решаем, куда расти дальше.</li></ul>
<p><b>Пусть ваш сад цветёт.</b></p>""",
        "faq": [],
    },
    "svet": {
        "title": "Графики отключений света 2026 — бот предупредит за 30 минут · JoyDAO",
        "desc": "Telegram-бот JoyDAO следит за графиками отключений света облэнерго и ДТЭК и присылает предупреждение за 30 и 10 минут, график на завтра и все изменения. Очередь — по адресу.",
        "h1": "Графики отключений света: предупреждение в Telegram за 30 минут",
        "img": "/img/dver-tech2.webp",
        "body": """<p class="lead">Бот JoyDAO сам следит за графиком отключений вашей очереди и пишет заранее: за 30 и за 10 минут до того, как выключат свет. Успеваете сохранить работу, выключить компьютер, поставить телефон на зарядку и набрать воды.</p>
<p><a class="btn" href="https://t.me/JOYDAO_bot?start=svet">💡 Включить предупреждения в Telegram</a></p>
<h2>Как это работает</h2>
<ol><li><b>Откройте бота</b> по кнопке выше и нажмите «Старт».</li>
<li><b>Выберите место:</b> область кнопкой, геолокацией или по месту своего участка в JoyDAO.</li>
<li><b>Укажите адрес</b> — бот сам найдёт вашу очередь. Если очередь уже известна, выберите её кнопкой.</li>
<li><b>Готово.</b> Бот присылает предупреждение перед каждым отключением, график на завтра, как только его опубликуют, и сообщение, если график изменился.</li></ol>
<h2>Что приходит в Telegram</h2>
<table><tr><th>Когда</th><th>Сообщение</th></tr>
<tr><td>За 30 минут</td><td>«⚡ Через 30 мин выключат свет: с 14:00 до 18:00, очередь 3.1. Сохрани работу и выключи компьютер»</td></tr>
<tr><td>За 10 минут</td><td>Второе напоминание — время выбираете сами: за 60 и 15, за 15 или за 5 минут.</td></tr>
<tr><td>Вечером</td><td>«🗓 График на завтра» — сразу после публикации облэнерго.</td></tr>
<tr><td>При изменении</td><td>«🔄 График изменился» — новые часы для вашей очереди.</td></tr></table>
<p>Ночью сообщения о графике приходят тихо, без звука. Предупреждение об отключении звучит всегда.</p>
<h2>Какие области уже есть</h2>
<table><tr><th>Область</th><th>Откуда график</th><th>Очередь по адресу</th></tr>
<tr><td>Киев</td><td>Yasno (ДТЭК Киевские электросети)</td><td>да</td></tr>
<tr><td>Днепр и область</td><td>Yasno (ДТЭК Днепровские электросети, ЦЭК)</td><td>да</td></tr>
<tr><td>Закарпатская</td><td>Закарпатьеоблэнерго</td><td>да</td></tr>
<tr><td>Киевская, Одесская</td><td>ДТЭК</td><td>выбор очереди</td></tr>
<tr><td>Львовская</td><td>Львовоблэнерго</td><td>выбор очереди</td></tr>
<tr><td>Волынская</td><td>Волыньоблэнерго</td><td>выбор очереди</td></tr>
<tr><td>Николаевская</td><td>Николаевоблэнерго</td><td>выбор очереди</td></tr>
<tr><td>Черкасская</td><td>Черкассыоблэнерго</td><td>выбор очереди</td></tr>
<tr><td>Запорожская</td><td>Запорожьеоблэнерго</td><td>выбор очереди</td></tr>
<tr><td>Черновицкая</td><td>Черновцыоблэнерго</td><td>выбор очереди</td></tr></table>
<p>Графики берём только из официальных источников: сайтов облэнерго и Yasno. Бот проверяет их каждые 5 минут. Новые области добавляем одну за другой.</p>
<h2>Как подготовиться к отключению</h2>
<ul><li><b>Компьютер.</b> Сохраните файлы и выключите его сами: так целее диск и блок питания.</li>
<li><b>Связь.</b> Зарядите телефон и пауэрбанк, скачайте нужное заранее.</li>
<li><b>Вода и тепло.</b> В многоэтажке с насосами наберите воды. Котёл с электроподжигом заранее переведите в нужный режим.</li>
<li><b>Лифт.</b> За 10 минут до отключения лучше пройти по лестнице.</li>
<li><b>Холодильник.</b> Держите дверцу закрытой — холод сохранится на несколько часов.</li></ul>
<h2>Почему это часть JoyDAO</h2>
<p>JoyDAO — сообщество людей, которых объединяют доверие, честный труд, образование и полезные технологии. Мы делаем инструменты, которые берегут время и силы людей. Предупреждения о свете — первый из мостов «Полезные технологии».</p>""",
        "faq": [
            ("Как узнать свою очередь отключений?", "Напишите боту адрес: для Киева, Днепропетровщины и Закарпатья он сам найдёт очередь. Для других областей очередь указана на сайте вашего облэнерго и в личном кабинете, бот даёт ссылку."),
            ("Сколько стоит?", "Пользоваться можно сразу, без оплаты и без регистрации: нужен только Telegram."),
            ("Бот предупредит об аварийном отключении?", "Бот работает по опубликованным графикам. Аварийные отключения случаются без графика, о них сообщает облэнерго."),
            ("Можно поменять адрес или время предупреждения?", "Да: команда /svet в боте, кнопки «Сменить адрес» и «За сколько минут»."),
            ("Когда появится моя область?", "Скоро: мы подключаем области одну за другой. Напишите нам в клуб @joydao_club, какую ждёте, — поднимем её в очереди."),
        ],
    },
    "ot-avtora": {
        "title": "Почему появился JoyDAO — письмо автора",
        "desc": "Письмо автора JoyDAO: доверие, близость и радость настоящего дела. Сады, мосты, общие дела и обмен — способы сделать мир лучше тем, что мы делаем друг для друга.",
        "h1": "От автора",
        "img": "/img/og-joydao2.jpg",
        "body": """<h2>Почему появился JoyDAO</h2>
<p class="lead">Я всегда считал, что самое ценное в жизни невозможно купить: это доверие, близость, взаимопонимание, ощущение нужности и радость от того, что ты делаешь что-то настоящее.</p>
<p>Но в повседневной суете мы часто теряем именно это.</p>
<p>Мы строим планы, откладываем важные дела, хотим больше времени проводить с близкими, лучше понимать себя и окружающих. Мы обещаем себе начать что-то новое, помочь кому-то, изменить привычки, воплотить мечту. Но между намерением и действием нередко возникает расстояние, которое так и остаётся непреодолённым.</p>
<p>JoyDAO родился из желания сократить это расстояние.</p>
<p>Мне захотелось создать пространство, в котором развитие не превращается в соревнование, общение не ограничивается обменом сообщениями, а добрые намерения не остаются просто красивыми словами.</p>
<p>Здесь можно постепенно узнавать друг друга, открывать новые стороны собственной личности, укреплять доверие, ставить цели и двигаться к ним небольшими шагами.</p>
<p>Можно строить мосты между островами — не только виртуальными, но и человеческими. Ведь настоящий мост начинается с интереса к другому человеку, с готовности услышать, понять и принять его немного лучше.</p>
<p>Мне близка идея, что большие изменения начинаются с малого. Одного честного разговора. Одного выполненного обещания. Одного посаженного дерева. Одного поступка, который делает чей-то день лучше.</p>
<p>Поэтому в JoyDAO появились сады, мосты, совместные дела, обмен знаниями, временем и возможностями. Это разные способы выразить одну простую мысль: мир становится лучше не от наших намерений, а от того, что мы делаем друг для друга.</p>
<p>Я не стремился создать идеальную систему или очередное приложение, которое будет учить людей, как им правильно жить. У каждого свой путь, свои ценности, свои мечты и свой темп.</p>
<p>JoyDAO — это эксперимент, который развивается вместе с людьми. Здесь нет необходимости быть идеальным, побеждать или кому-то что-то доказывать. Можно пробовать, ошибаться, начинать заново и радоваться даже небольшим результатам.</p>
<p>Я верю, что технологии могут делать больше, чем просто занимать наше внимание. Они могут помогать нам становиться ближе, создавать полезные связи и возвращать ценность простым человеческим вещам.</p>
<p>Мне хочется, чтобы JoyDAO стал именно таким местом.</p>
<p>Местом, где виртуальное помогает настоящему. Где знакомство может перерасти в дружбу, намерение — в поступок, а маленькое действие — в большое изменение.</p>
<p>Спасибо, что заглянули сюда.</p>
<p><b>Возможно, именно с этого момента начнётся что-то хорошее.</b></p>
<p class="src">С теплом,<br>Автор JoyDAO</p>""",
        "faq": [],
    },
}


BASE = PAGES  # для админки: встроенный текст
# конец манифеста: ссылка на правила; старые ссылки /manifest#rules и #r0…#r8 уводят на /rules (#rN → именной якорь раздела) (якорь до сервера не доходит).
# Ведём на /rules?m=1: у кого браузер запомнил старый 301 /rules → /manifest#rules, иначе ходил бы по кругу.
MANIFEST_END = ('<p><a href="/rules">Свод правил JoyDAO</a>: как эти ценности живут на мостах, в саду и в обмене.</p>'
                '<script>if(/^#r(ules|\\d+)$/.test(location.hash))location.replace("/rules?m=1"+(location.hash==="#rules"?"":"#"+"ustroeno obshchenie situacii gosti obmen doverie dannye zhaloby svyaz".split(" ")[+location.hash.slice(2)]))</script>')


def render(slug: str, draft: dict | None = None) -> HTMLResponse:
    """draft — черновик из админки для превью; без него — сохранённые правки из админки."""
    from . import admin_more, rules
    if slug == "rules":  # текст правил — только в коде (app/rules.py), админка его не правит
        p = {**rules.PAGE, "body": rules.part()}
    elif slug in PAGES:
        over = admin_more.get("pages").get(slug, {}) if draft is None else draft
        p = {**PAGES[slug], **over}  # правки из админки поверх текста из кода
    else:
        raise HTTPException(404)
    E, url, play = html.escape, f"{landing.SITE}/{slug}", "/nunu?to=map"
    faq = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in p["faq"])
    faq = f"<h2>Вопросы</h2>{faq}" if faq else ""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": p["h1"], "description": p["desc"], "inLanguage": "ru",
           "image": landing.absu(p["img"]), "mainEntityOfPage": url,
           "publisher": {"@type": "Organization", "name": "JoyDAO", "url": landing.SITE + "/"}},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in p["faq"]]}][:2 if p["faq"] else 1]
    ldj = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    other = "".join(f'<a href="/{k}">{E(v["h1"])}</a><br>' for k, v in PAGES.items() if k != slug)
    page = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(p["title"])}</title><meta name="description" content="{E(p["desc"])}"><link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{E(p["h1"])}"><meta property="og:description" content="{E(p["desc"])}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{landing.absu(p["img"])}"><meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{ldj}</script>
{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{CSS}{rules.CSS if slug == "rules" else ""}{SV_CSS if slug == "svet" else ""}</style></head><body>
{landing.header("/" + slug)}
<main class="r"><h1>{E(p["h1"])}</h1>{DEMO3D if slug == "uchastok" else PLAN if slug == "esli-to" else CHECK + SV_LINKS() if slug == "svet" else ""}{p["body"]}{MANIFEST_END if slug == "manifest" else ""}<p><a class="btn go" href="/#doors">Открыть JoyDAO</a></p>
{faq}<h2>Ещё</h2><p>{other}</p></main>
<footer><div class="w"><span>JoyDAO</span><a class="sp" href="{play}">На карту →</a></div></footer>{landing.tg_js()}</body></html>"""
    if slug == "svet":
        from . import svet
        page = svet.links(page)  # кнопки — в бот света (и в тексте из админки)
    return HTMLResponse(page)


def SV_LINKS() -> str:
    from . import svet
    return '<h2>Графики по областям</h2><div class="chips">' + "".join(
        f'<a href="/svet/{k}">{html.escape(v[0])}</a>' for k, v in svet.REG.items()) + "</div>"


# ---------- 09.12: страница каждой очереди и каждой области: /svet/<место>, /svet/<место>/<очередь> ----------
# Люди ищут «графік черга 1.2 Мукачево» — у каждой очереди свой адрес с сегодня/завтра, полосой дня и кнопкой бота.
SV_CSS = """.sv{max-width:720px}main.r.sv h1{font-size:clamp(1.5rem,5vw,2rem)}.sv .now{font-size:1.15rem;font-weight:600;margin:.4em 0 1em}.bar{display:grid;grid-template-columns:repeat(24,1fr);gap:2px;margin:6px 0 2px}
.bar i{height:26px;border-radius:4px;background:#7FB069}.bar i.o{background:#D9534F}.bar i.p{background:linear-gradient(90deg,#D9534F 50%,#7FB069 50%)}
.hrs{display:grid;grid-template-columns:repeat(8,1fr);font-size:12px;color:var(--mut,#7a6a58);margin-bottom:14px}.day{margin:18px 0}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 24px}.chips a{padding:5px 12px;border-radius:999px;border:1px solid var(--line);text-decoration:none;color:inherit;background:#fff}.chips a.on{background:var(--acc);color:#fff}
.lst{border-collapse:collapse;width:100%}.lst td{padding:8px 6px;border-bottom:1px solid var(--line);vertical-align:top}"""


def _bar(iv, day) -> str:
    from . import svet
    cells = svet.bar(iv, day).replace("\n", "").replace("00 ", "").replace("12 ", "")
    cls = {"🟥": ' class="o"', "🟨": ' class="p"', "🟩": ""}
    return ('<div class="bar" role="img" aria-label="Часы без света отмечены красным">' + "".join(f"<i{cls[c]}></i>" for c in cells)
            + '</div><div class="hrs">' + "".join(f"<span>{h:02d}</span>" for h in range(0, 24, 3)) + "</div>")


def svet_page(reg: str, grp: str = "") -> HTMLResponse:
    from datetime import datetime, timedelta
    from . import svet
    if reg not in svet.REG or (grp and not __import__("re").fullmatch(r"\d{1,2}\.\d", grp)):
        raise HTTPException(404)
    E, name = html.escape, svet.REG[reg][0]
    sch, dd = svet.schedule(reg)
    gs = svet.groups(sch)
    if grp and grp not in gs:
        raise HTTPException(404)
    now = datetime.now(svet.KYIV)
    today, tm = now.date(), now.date() + timedelta(days=1)
    got = datetime.fromtimestamp(svet.CACHE.get(reg, (now.timestamp(),))[0], svet.KYIV).strftime("%H:%M")
    path = f"/svet/{reg}" + (f"/{grp}" if grp else "")
    if grp:
        iv, days = sch.get(grp, []), dd.get(grp, set())
        h1 = f"График отключений света: очередь {grp}, {name}"
        title = f"Очередь {grp} — график отключений света, {name} · Графік відключень черга {grp}"
        desc = f"Когда выключат свет в очереди {grp} ({name}) сегодня и завтра. Бот JoyDAO предупредит за 30 минут."

        def day(d, word):
            if d not in days:
                return f'<div class="day"><h2>{word}</h2><p>График готовится — бот пришлёт его, как только облэнерго опубликует.</p></div>'
            m = svet.off_min(iv, d)
            return (f'<div class="day"><h2>{word}</h2><p>{E(svet.day_text(iv, d, word, True))}</p>'
                    + (f"<p>Без света {E(svet.dur(m))}</p>{_bar(iv, d)}" if m else "") + "</div>")
        body = ((f'<p class="now">{E(svet.now_text(iv, now))}</p>' if today in days else "")
                + day(today, "Сегодня") + day(tm, "Завтра")
                + f'<p class="acts"><a class="btn" href="https://t.me/JOYDAO_bot?start=svet-{reg}-{grp.replace(".", "_")}">💡 Предупреждать об очереди {grp} в Telegram</a></p>'
                + f'<h2>Другие очереди: {E(name)}</h2><div class="chips">'
                + "".join(f'<a href="/svet/{reg}/{g}"{" class=on" if g == grp else ""}>{g}</a>' for g in gs) + "</div>")
    else:
        h1 = f"Графики отключений света: {name}"
        title = f"Графики отключений света сегодня — {name} · Графік відключень світла"
        desc = f"Все очереди ({name}): когда выключат свет сегодня и завтра. Бот JoyDAO предупредит за 30 минут."
        rows = "".join(f'<tr><td><a href="/svet/{reg}/{g}">Очередь {g}</a></td><td>'
                       + E(svet.spans(sch.get(g, []), today) or "свет весь день" if today in dd.get(g, set()) else "график готовится")
                       + "</td></tr>" for g in gs)
        body = (f'<p>Сегодня, по очередям. Нажми свою очередь — там полоса дня, график на завтра и кнопка бота.</p>'
                f'<table class="lst">{rows}</table>'
                f'<p class="acts"><a class="btn" href="https://t.me/JOYDAO_bot?start=svet">💡 Предупреждать в Telegram</a></p>')
    others = "".join(f'<a href="/svet/{k}"{" class=on" if k == reg else ""}>{E(v[0])}</a>' for k, v in svet.REG.items())
    url = landing.SITE + path
    return HTMLResponse(svet.links(f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{E(h1)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{landing.absu("/img/dver-tech2.webp")}">
{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{CSS}{SV_CSS}</style></head><body>
{landing.header("/svet")}
<main class="r sv"><p><a href="/svet">← Все графики</a></p><h1>{E(h1)}</h1>{body}
<p class="src">Источник: <a href="{E(svet.REG[reg][3])}" target="_blank" rel="noopener">официальный сайт облэнерго</a> · проверено в {got}</p>
<p class="src">{E(svet.ASIDE)}</p>
<h2>Области</h2><div class="chips">{others}</div></main>
<footer><div class="w"><span>JoyDAO</span><a class="sp" href="/svet">Графики отключений →</a></div></footer>{landing.tg_js()}</body></html>"""))


def img(name: str) -> FileResponse:
    f = IMG / name
    if "/" in name or not f.is_file() or f.suffix not in (".webp", ".png", ".jpg", ".svg"):
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "public, max-age=604800"})


# ---------- страничка-объяснение двери (05.12): что это и зачем, потом — в саму дверь ----------
# Остров на главной ведёт сюда; галочка «Сразу открывать этот мост» (localStorage "jd-intro-<дверь>", гостю тоже)
# — и главная ведёт прямо в дверь. Сама страничка открывается всегда: здесь галочку можно снять.
INTRO = {
    "ugadai": {"st": "Взаимопонимание с другом — тест на дружбу и вопросы для друзей · JoyDAO", "sd": "Как хорошо друзья понимают тебя? Вопросы о жизненных ситуациях: ты отвечаешь за себя, друзья — как ответишь ты. Тест на дружбу для компании и группового чата в Телеграм.",
               "t": "Взаимопонимание", "u": "/ugadai", "img": "/img/dver-drug.webp", "go": "Начать партию",
               "lead": "Вопросы о жизненных ситуациях: ты отвечаешь за себя, друзья — как, по их мнению, ответишь ты. Сразу видно, насколько вы понимаете друг друга.",
               "pts": ["Узнаёшь, каким тебя видят друзья, и открываешь в них новое.",
                       "Каждый понятый ответ укрепляет мост между вами: мост и есть мера взаимопонимания.",
                       "Для компании и группового чата: партия занимает несколько минут, начать можно сразу, без входа."]},
    "blizhe": {"st": "Узнай ближе — вопросы для пары и игра для двоих · JoyDAO", "sd": "Вопросы для пары, чтобы узнать друг друга лучше: о себе и о том, как ответит близкий человек. Сравниваете ответы и говорите о важном — о мечтах, привычках, ценностях.",
               "t": "Узнай ближе", "u": "/blizhe", "img": "/img/dver-para.webp", "go": "Начать вопросы",
               "lead": "Вопросы для двоих: о себе и о том, как ответит близкий человек. Потом сравниваете ответы и говорите о том, что открылось.",
               "pts": ["Повод для тёплого разговора о важном: мечтах, привычках, ценностях.",
                       "Видно, где вы уже понимаете друг друга и о чём интересно узнать больше.",
                       "Для пары, друзей и родных — в любое время, даже на расстоянии."]},
    "sad": {"st": "Сад намерений — трекер привычек и план «если — то» · JoyDAO", "sd": "Как выработать привычку без выгорания: посади намерение на неделю, составь план «если — то» и расти его маленькими делами. Напоминания приходят в Телеграм.",
            "t": "Сад намерений", "u": "/sad", "img": "/img/dver-sad.webp", "go": "Посадить намерение", "to": "/nunu?to=week",  # кнопка — сразу в «Удиви себя» (05.12)
            "more": ("/esli-to", "Почему это работает"),
            "lead": "Посади намерение на неделю — например, «гулять по вечерам» — и вырасти его маленькими делами, в своём темпе.",
            "pts": ["План «если — то» связывает дело с понятной ситуацией, и оно запускается почти само.",
                    "Каждое сделанное дело растит росток: путь к цели видно сразу.",
                    "Первое намерение сажается сразу, без входа; напоминания приходят в Telegram."]},
    "obmen": {"st": "Обмен вещами, урожаем и умениями по уровню доверия — дарю, меняю, банк времени · JoyDAO", "sd": "Обмен вещами, урожаем и умениями без денег с любым человеком: дарю, меняю на нужное или помогаю своим временем — банк времени. Уровень доверия у каждого на виду: он растёт с каждым состоявшимся делом.",
              "t": "Обмен", "u": "/obmen", "img": "/img/dver-obmen.webp", "go": "Открыть обмен",
              "lead": "Урожай, вещи и умения: поделись тем, что есть в избытке, и найди нужное у соседей и друзей — без денег.",
              "pts": ["Три способа: дарю, меняю на нужное или помогаю своим временем.",
                      "Обмен с другом — общее дело: он укрепляет мост между вами.",
                      "Избыток находит хозяина, а у тебя освобождается место."]},
    "uchastok": {"st": "Участок мечты — планировщик участка онлайн в 3D · JoyDAO", "sd": "Нарисуй план дачного участка поверх снимка со спутника: дом, грядки, теплица, пруд, сад. Солнце и тени по сезону и прогулка по участку в 3D.",
                 "t": "Участок мечты", "u": "/nunu?startapp=plot", "img": "/img/dver-uchastok.webp", "go": "Нарисовать участок",
                 "more": ("/uchastok", "Подробнее о планировщике"),
                 "lead": "Нарисуй дом и сад своей мечты поверх снимка со спутника и пройдись по ним в 3D.",
                 "pts": ["Чертёж в метрах: дом, грядки, теплица, пруд, деревья и ещё около 30 видов объектов.",
                         "Солнце и тени по сезону и часу подсказывают лучшее место для грядок и отдыха.",
                         "Рисуешь сразу, без входа; сохранить — одним входом через Telegram."]},
    "tech": {"t": "Полезные технологии", "u": "/svet", "img": "/img/dver-tech2.webp", "go": "Проверить свой график",
             "to": "/svet#check", "more": ("/svet", "Подробнее о графиках отключений"),
             "lead": "Инструменты, которые берегут время, силы и технику. Первый — бот предупреждает об отключении света за 30 и 10 минут.",
             "pts": ["Графики отключений из официальных источников: облэнерго и Yasno.",
                     "Очередь по адресу: бот сам находит её для Киева, Днепропетровщины и Закарпатья.",
                     "Следующие инструменты появятся здесь же — предлагай свои в клубе @joydao_club."]},
    "joy": {"st": "JOY — мера доверия: как в JoyDAO меряют доверие · JoyDAO", "sd": "JOY — баллы доверия в JoyDAO. Их получают за общие дела и обмены, которые подтвердил другой человек. JOY нельзя купить, передать или потратить: это мера доверия, а не деньги.",
            "t": "JOY — мера доверия", "u": "/nunu?to=trust", "img": "/img/dver-joy2.webp", "go": "Посмотреть свой JOY",  # 18.12: концепция JOY (doverie.py)
            "more": ("/rules#doverie", "Как считается JOY — в правилах"),
            "lead": "Деньги работают на дефиците: чтобы у одного прибавилось, у другого должно убавиться. Доверие устроено иначе. Мы меряем его в JOY, и когда JOY растёт у тебя, ни у кого его не становится меньше.",
            "pts": ["JOY дают только другие люди: за общее дело или обмен, когда оба отметили «Получилось».",
                    "Первое дело с новым человеком — +1 JOY, повторные с ним же — понемногу. Важнее, со сколькими людьми у тебя получилось, чем сколько раз.",
                    "Сорвалось по твоей причине — −1 JOY: честность стоит дешевле молчания. Обстоятельства доверие сохраняют.",
                    "JOY нельзя купить, передать или потратить. Рейтингов и призов нет: JOY — зеркало, а не зарплата.",
                    "Ступень доверия видят все. Число JOY — ты и те, с кем у тебя мост или общее дело."]},
    "mir": {"t": "Мир JoyDAO", "u": "/mir", "img": "/img/dver-poselenie.webp", "go": "Открыть карту мира",
            "more": ("/poselenie?tur", "Экскурсия по поселению JoyDAO"),
            "lead": "Рисованная карта мира с поселениями, где живут по правилам ресурсо-ориентированной экономики (РОЭ). Внутри — 3D-поселение JoyDAO на 300 человек и 30 га: гуляй сам или пройди экскурсию из 14 остановок.",
            "pts": ["Основай поселение на своей земле: вид плана подбирается по местности — равнина, холмы или долина реки.",
                    "Займи поместье в 1 га и позови родных или друзей; между соседями растут мосты.",
                    "Табло ресурсов видно каждому: нужды поселения, отклик «Возьмусь» и общие дела."]},
}
# 15.12 решение пользователя: с сайта мосты открываются в Telegram (там человек уже вошёл), браузер — запасной ссылкой.
# Метка «site» видна в админке «Откуда приходят». В самом Telegram кнопки ведут по data-web (landing.TG_JS).
TG_DOOR = {"ugadai": "ugadai", "blizhe": "blizhe", "sad": "week", "obmen": "obmen", "uchastok": "plot", "mir": "mir"}


def tg_link(k: str) -> str:
    return f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}?startapp=d-{TG_DOOR[k]}-site" if k in TG_DOOR else ""


INTRO_BY_URL = {v["u"]: k for k, v in INTRO.items()} | {"/uchastok": "uchastok", "/poselenie": "mir"}  # шестой мост «Поселение» стал «Миром» (10.12)  # в админке остров «Участок мечты» может вести на статью
INTRO_CSS = """main.dv{max-width:980px;margin:0 auto;padding:32px clamp(20px,4vw,48px) 96px;display:grid;grid-template-columns:1fr 1fr;gap:40px;align-items:center}
main.dv img{width:100%;height:auto;border-radius:22px;box-shadow:0 24px 48px -24px rgba(43,30,18,.55)}main.dv h1{font-size:2.2rem;line-height:1.15;margin:.15em 0 .35em}
main.dv .kick{color:var(--acc);font-weight:600;font-size:15px}main.dv .lead{font-size:18px;color:var(--muted);margin:0 0 18px}
main.dv ul{list-style:none;padding:0;margin:0 0 26px}main.dv li{position:relative;padding:0 0 12px 30px;font-size:17px;line-height:1.5}
main.dv li:before{content:"";position:absolute;left:4px;top:.45em;width:12px;height:12px;border-radius:50%;background:var(--acc-soft);box-shadow:inset 0 0 0 3px var(--acc)}
main.dv .btn{font-size:17px}main.dv .acts{display:flex;flex-wrap:wrap;gap:12px}main.dv .btn.g{background:rgba(255,250,241,.75);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}
main.dv .more{display:inline-block;margin-top:14px;color:var(--acc)}main.dv label{display:flex;gap:10px;align-items:center;margin-top:18px;color:var(--muted);font-size:15px;cursor:pointer}
main.dv input{width:20px;height:20px;accent-color:var(--acc)}main.dv .slo{grid-column:1/-1;text-align:center;color:var(--muted);font-size:14px;margin:0}
@media(max-width:760px){main.dv{grid-template-columns:1fr;gap:20px;padding-top:16px}main.dv h1{font-size:1.8rem}}"""


def intro(k: str, draft: dict | None = None) -> HTMLResponse:
    """draft — черновик из админки для превью; без него — сохранённые правки из админки («Страницы сайта» → /pro-…)."""
    if k not in INTRO:
        raise HTTPException(404)
    from . import admin_more
    from .landing import _src
    over = dict(admin_more.get("pages").get("pro-" + k, {}) if draft is None else draft)
    if "pts" in over:
        over["pts"] = [x.strip() for x in over["pts"].splitlines() if x.strip()]
    p, E = {**INTRO[k], **over}, html.escape
    url = f"{landing.SITE}/pro-{k}"
    n = landing.ISL_N.get(k) or list(INTRO).index(k) + 2  # как на главной; до её первого показа — по порядку INTRO после «Моста доверия»
    more = f'<a class="more" href="{p["more"][0]}">{E(p["more"][1])} →</a>' if p.get("more") else ""
    desc = p.get("sd") or p["lead"]  # для поиска — описание с запросами людей (18.12), иначе вступление
    web, tg = p.get("to", p["u"]), tg_link(k)
    go = f'href="{tg}" data-web="{web}"' if tg else f'href="{web}"'
    web = f'<a class="more web" href="{web}">Нет Telegram? Открыть в браузере →</a><br>' if tg else ""
    return HTMLResponse(f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(p.get("st") or p["t"] + " — что это и зачем · JoyDAO")}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:title" content="{E(p["t"])} · JoyDAO"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{landing.absu(p["img"])}"><meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="summary_large_image">
{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{INTRO_CSS}</style></head><body>
{landing.header("/pro-" + k)}
<main class="dv"><img {_src(p["img"], "(max-width:760px) 92vw, 460px")} alt="" width="840" height="560" fetchpriority="high">
<div><span class="kick">Мост {n}</span><h1>{E(p["t"])}</h1><p class="lead">{E(p["lead"])}</p>
<ul>{"".join(f"<li>{E(x)}</li>" for x in p["pts"])}</ul>
<div class="acts"><a class="btn" {go}>{E(p["go"])} →</a><a class="btn g" href="/#doors">← Ко всем мостам</a></div>{web}{more}
<label><input type="checkbox" id="skip"> Сразу открывать этот мост</label></div>
<p class="slo">JoyDAO — мосты доверия</p></main>
<script>(function(){{var c=document.getElementById("skip"),K="jd-intro-{k}";try{{c.checked=localStorage.getItem(K)==="1"}}catch(e){{}}
c.onchange=function(){{try{{c.checked?localStorage.setItem(K,"1"):localStorage.removeItem(K)}}catch(e){{}}}}}})()</script>
{landing.tg_js()}</body></html>""")
