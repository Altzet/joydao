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

from . import landing

IMG = Path(__file__).resolve().parent.parent / "static" / "img"
CSS = """.gen{display:grid;gap:8px;max-width:640px;margin:8px 0 32px;padding:22px;border-radius:18px;background:rgba(255,250,241,.8);box-shadow:inset 0 0 0 1px var(--line)}.gen h2{margin:0 0 6px}.gen label{font-weight:600;font-size:15px;margin-top:6px}.gen input{font:inherit;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:#fff;width:100%}.gch{display:flex;flex-wrap:wrap;gap:6px}.gch button{font:inherit;font-size:14px;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:#fff;cursor:pointer}.gout{margin-top:8px;padding:14px;border-radius:12px;background:#fff;box-shadow:inset 0 0 0 1px var(--line)}.gout p{margin:.2em 0}.gen .acts{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0 0}.gen .btn.g{border:0;cursor:pointer;background:rgba(255,250,241,.75);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}main.r{max-width:1200px;margin:0 auto;padding:40px clamp(20px,4vw,64px) 80px}main.r h1{font-size:2.2rem;line-height:1.15;margin:.2em 0 .4em}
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
<li><b>Посадите намерение.</b> Долгое нажатие на карту — и дело («поставить теплицу», «разбить грядки») появится ростком в этом месте и напомнит о себе.</li></ol>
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
        "img": "/img/og-joydao.jpg",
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
        "desc": "JoyDAO — ДАО с истинными ценностями на пути к ресурсо-ориентированной экономике. Мы за честную меру ценности: время, руки, умения, изобилие и доверие. Делимся ими с теми, кому доверяем.",
        "h1": "Манифест JoyDAO",
        "img": "/img/og-joydao.jpg",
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
<li><b>Изобилие.</b> То, чего у одного много, становится радостью для другого.</li>
<li><b>Доверие.</b> Оно растёт понемногу, из сдержанных слов и сделанных вместе дел. Оно и есть настоящее обеспечение любого обмена.</li></ul>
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
<p>Начинаем с малого: с изобилия своего участка и обмена с друзьями по мостам. Дальше — общая база, к которой подключаются сообщества, готовые делиться изобилием и своей продукцией.</p>
<h2>На чём стоит наше ДАО</h2>
<ol><li><b>Решения — на науке.</b> Лучший ответ рождается из проверки: большинство может ошибаться так же, как один человек. Поэтому при любом решении мы опираемся на научный подход: исследования, данные, проверку. Где опоры пока мало, честно пишем «гипотеза» и проверяем её. Так уже устроена игра «Взаимопонимание»: мосты, вопросы и планы «если — то» взяты из исследований. Новые решения мы будем строить так же.</li>
<li><b>Всё открыто.</b> Код лежит в открытом доступе (<a href="https://github.com/Altzet/joydao">github.com/Altzet/joydao</a>, AGPL-3.0). Каждый может проверить, как устроены мосты и обмен.</li>
<li><b>Доверие впереди сделки.</b> Сначала мост, потом обмен. Мы строим сообщество знакомых людей.</li>
<li><b>Ценность создают дела.</b> Доски моста появляются только из настоящих дел.</li>
<li><b>Каждый ценен.</b> Мы видим в людях людей, без баллов и делений на богатых и бедных. У каждого есть что дать.</li>
<li><b>Деньги — инструмент.</b> Когда деньги снова станут честной мерой труда, мы им обрадуемся. А пока мы мерим ценность тем, что создано по-настоящему.</li></ol>
<h2>Что можно сделать сегодня</h2>
<p>Новую меру ценности строят люди, по одному мосту за раз.</p>
<ul><li>Позови друга в JoyDAO и положите первые доски моста.</li>
<li>Посмотри, что у тебя есть в избытке, и предложи это в <a href="/obmen">обмене</a>.</li>
<li>Предложи свою ситуацию или правило — и голосуй за чужие в канале <a href="https://t.me/joydao">@joydao</a>.</li>
<li>Приходи в клуб <a href="https://t.me/joydao_club">@joydao_club</a> — там мы решаем, куда расти дальше.</li></ul>
<p><b>Пусть ваш сад цветёт.</b></p>""",
        "faq": [],
    },
    "ot-avtora": {
        "title": "Почему появился JoyDAO — письмо автора",
        "desc": "Письмо автора JoyDAO: доверие, близость и радость настоящего дела. Сады, мосты, общие дела и обмен — способы сделать мир лучше тем, что мы делаем друг для друга.",
        "h1": "От автора",
        "img": "/img/og-joydao.jpg",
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
# конец манифеста: ссылка на правила; старые ссылки /manifest#rules и #r0…#r6 уводят на /rules (якорь до сервера не доходит).
# Ведём на /rules?m=1: у кого браузер запомнил старый 301 /rules → /manifest#rules, иначе ходил бы по кругу.
MANIFEST_END = ('<p><a href="/rules">Свод правил JoyDAO</a>: как эти ценности живут на мостах, в саду и в обмене.</p>'
                '<script>if(/^#r(ules|\\d+)$/.test(location.hash))location.replace("/rules?m=1"+(location.hash==="#rules"?"":location.hash))</script>')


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
    return HTMLResponse(f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(p["title"])}</title><meta name="description" content="{E(p["desc"])}"><link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{E(p["h1"])}"><meta property="og:description" content="{E(p["desc"])}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{landing.absu(p["img"])}"><meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{ldj}</script>
{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{CSS}{rules.CSS if slug == "rules" else ""}</style></head><body>
{landing.header("/" + slug)}
<main class="r"><h1>{E(p["h1"])}</h1>{DEMO3D if slug == "uchastok" else PLAN if slug == "esli-to" else ""}{p["body"]}{MANIFEST_END if slug == "manifest" else ""}<p><a class="btn go" href="/#doors">Открыть JoyDAO</a></p>
{faq}<h2>Ещё</h2><p>{other}</p></main>
<footer><div class="w"><span>JoyDAO</span><a class="sp" href="{play}">На карту →</a></div></footer>{landing.tg_js()}</body></html>""")


def img(name: str) -> FileResponse:
    f = IMG / name
    if "/" in name or not f.is_file() or f.suffix not in (".webp", ".png", ".jpg", ".svg"):
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "public, max-age=604800"})


# ---------- страничка-объяснение двери (05.12): что это и зачем, потом — в саму дверь ----------
# Остров на главной ведёт сюда; галочка «Сразу открывать этот мост» (localStorage "jd-intro-<дверь>", гостю тоже)
# — и главная ведёт прямо в дверь. Сама страничка открывается всегда: здесь галочку можно снять.
INTRO = {
    "ugadai": {"t": "Взаимопонимание", "u": "/ugadai", "img": "/img/dver-drug.webp", "go": "Начать партию",
               "lead": "Вопросы о жизненных ситуациях: ты отвечаешь за себя, друзья — как, по их мнению, ответишь ты. Сразу видно, насколько вы понимаете друг друга.",
               "pts": ["Узнаёшь, каким тебя видят друзья, и открываешь в них новое.",
                       "Каждый понятый ответ укрепляет мост между вами: мост и есть мера взаимопонимания.",
                       "Для компании и группового чата: партия занимает несколько минут, начать можно сразу, без входа."]},
    "blizhe": {"t": "Узнай ближе", "u": "/blizhe", "img": "/img/dver-para.webp", "go": "Начать вопросы",
               "lead": "Вопросы для двоих: о себе и о том, как ответит близкий человек. Потом сравниваете ответы и говорите о том, что открылось.",
               "pts": ["Повод для тёплого разговора о важном: мечтах, привычках, ценностях.",
                       "Видно, где вы уже понимаете друг друга и о чём интересно узнать больше.",
                       "Для пары, друзей и родных — в любое время, даже на расстоянии."]},
    "sad": {"t": "Сад намерений", "u": "/sad", "img": "/img/dver-sad.webp", "go": "Посадить намерение", "to": "/nunu?to=week",  # кнопка — сразу в «Удиви себя» (05.12)
            "more": ("/esli-to", "Почему это работает"),
            "lead": "Посади намерение на неделю — например, «гулять по вечерам» — и вырасти его маленькими делами, в своём темпе.",
            "pts": ["План «если — то» связывает дело с понятной ситуацией, и оно запускается почти само.",
                    "Каждое сделанное дело растит росток: путь к цели видно сразу.",
                    "Первое намерение сажается сразу, без входа; напоминания приходят в Telegram."]},
    "obmen": {"t": "Обмен", "u": "/obmen", "img": "/img/dver-obmen.webp", "go": "Открыть обмен",
              "lead": "Урожай, вещи и умения: поделись изобилием и найди нужное у соседей и друзей — без денег.",
              "pts": ["Три способа: дарю, меняю на нужное или помогаю своим временем.",
                      "Обмен с другом — общее дело: он укрепляет мост между вами.",
                      "Изобилие находит хозяина, а у тебя освобождается место."]},
    "uchastok": {"t": "Участок мечты", "u": "/nunu?startapp=plot", "img": "/img/dver-uchastok.webp", "go": "Нарисовать участок",
                 "more": ("/uchastok", "Подробнее о планировщике"),
                 "lead": "Нарисуй дом и сад своей мечты поверх снимка со спутника и пройдись по ним в 3D.",
                 "pts": ["Чертёж в метрах: дом, грядки, теплица, пруд, деревья и ещё около 30 видов объектов.",
                         "Солнце и тени по сезону и часу подсказывают лучшее место для грядок и отдыха.",
                         "Рисуешь сразу, без входа; сохранить — одним входом через Telegram."]},
    "poselenie": {"t": "Поселение JoyDAO", "u": "/poselenie", "img": "/img/dver-poselenie.webp", "go": "Погулять по поселению",
                  "to": "/poselenie?tur",
                  "lead": "3D-макет поселения на 200 человек, где живут по правилам ресурсо-ориентированной экономики (РОЭ). Гуляй сам или пройди экскурсию из 13 остановок.",
                  "pts": ["Энергию, воду и еду считают, а табло ресурсов видно каждому.",
                          "Изобилием делятся: склад вещей, общие теплицы, транспорт по вызову.",
                          "Решения принимают по данным и проверяют опытом. Вход без регистрации."]},
}
INTRO_BY_URL = {v["u"]: k for k, v in INTRO.items()} | {"/uchastok": "uchastok"}  # в админке остров «Участок мечты» может вести на статью
INTRO_CSS = """main.dv{max-width:980px;margin:0 auto;padding:32px clamp(20px,4vw,48px) 96px;display:grid;grid-template-columns:1fr 1fr;gap:40px;align-items:center}
main.dv img{width:100%;height:auto;border-radius:22px;box-shadow:0 24px 48px -24px rgba(43,30,18,.55)}main.dv h1{font-size:2.2rem;line-height:1.15;margin:.15em 0 .35em}
main.dv .kick{color:var(--acc);font-weight:600;font-size:15px}main.dv .lead{font-size:18px;color:var(--muted);margin:0 0 18px}
main.dv ul{list-style:none;padding:0;margin:0 0 26px}main.dv li{position:relative;padding:0 0 12px 30px;font-size:17px;line-height:1.5}
main.dv li:before{content:"";position:absolute;left:4px;top:.45em;width:12px;height:12px;border-radius:50%;background:var(--acc-soft);box-shadow:inset 0 0 0 3px var(--acc)}
main.dv .btn{font-size:17px}main.dv .acts{display:flex;flex-wrap:wrap;gap:12px}main.dv .btn.g{background:rgba(255,250,241,.75);color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}
main.dv .more{display:inline-block;margin-top:14px;color:var(--acc)}main.dv label{display:flex;gap:10px;align-items:center;margin-top:18px;color:var(--muted);font-size:15px;cursor:pointer}
main.dv input{width:20px;height:20px;accent-color:var(--acc)}main.dv .slo{grid-column:1/-1;text-align:center;color:var(--muted);font-size:14px;margin:0}
@media(max-width:760px){main.dv{grid-template-columns:1fr;gap:20px;padding-top:16px}main.dv h1{font-size:1.8rem}}"""


def intro(k: str) -> HTMLResponse:
    if k not in INTRO:
        raise HTTPException(404)
    from .landing import ISL_STEP, _src
    p, E = INTRO[k], html.escape
    url, step = f"{landing.SITE}/pro-{k}", ISL_STEP.get(INTRO[k]["u"], "")
    n = list(INTRO).index(k) + 1
    more = f'<a class="more" href="{p["more"][0]}">{E(p["more"][1])} →</a>' if p.get("more") else ""
    desc = p["lead"]
    return HTMLResponse(f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(p["t"])} — что это и зачем · JoyDAO</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:title" content="{E(p["t"])} · JoyDAO"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{landing.absu(p["img"])}"><meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="summary_large_image">
{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{INTRO_CSS}</style></head><body>
{landing.header("/pro-" + k)}
<main class="dv"><img {_src(p["img"], "(max-width:760px) 92vw, 460px")} alt="" width="840" height="560" fetchpriority="high">
<div><span class="kick">Мост {n}{" · " + E(step) if step else ""}</span><h1>{E(p["t"])}</h1><p class="lead">{E(p["lead"])}</p>
<ul>{"".join(f"<li>{E(x)}</li>" for x in p["pts"])}</ul>
<div class="acts"><a class="btn" href="{p.get("to", p["u"])}">{E(p["go"])} →</a><a class="btn g" href="/#doors">← Ко всем мостам</a></div>{more}
<label><input type="checkbox" id="skip"> Сразу открывать этот мост</label></div>
<p class="slo">JoyDAO — мосты взаимопонимания</p></main>
<script>(function(){{var c=document.getElementById("skip"),K="jd-intro-{k}";try{{c.checked=localStorage.getItem(K)==="1"}}catch(e){{}}
c.onchange=function(){{try{{c.checked?localStorage.setItem(K,"1"):localStorage.removeItem(K)}}catch(e){{}}}}}})()</script>
{landing.tg_js()}</body></html>""")
