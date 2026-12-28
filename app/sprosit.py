"""Справочник «Как спросить» (/kak-sprosit, /uk/…, /en/…): человек выбирает, что случилось и в какой стране,
а страница составляет запрос для поиска, вопрос для ИИ и показывает, куда обратиться.

Тексты на трёх языках лежат здесь же (не в static/i18n): язык берём из адреса, как в app/opros.py.
Всё работает в браузере: написанное человеком на сервер не уходит.
Ссылки — только на государственные службы и известные линии помощи, названия на языке страны. 28.12.2026: часть адресов и телефонов сверена через поиск; сами сайты из облака не открывались."""
import html
import json

from fastapi import Request
from fastapi.responses import HTMLResponse

from . import landing, pages

PATH = "/kak-sprosit"
TOPICS = ("rights", "work", "fraud", "trust", "help", "mind", "danger", "docs", "people")
URGENT = ("mind", "danger")  # здесь сначала телефоны и люди, потом поиск и ИИ

# Страна: названия, экстренный номер, официальные сайты для поиска (site:), запросы на языке страны, куда обратиться: (название, ссылка, телефон)
CC = {
    "UA": {"n": ("Украина", "Україна", "Ukraine"), "em": "112", "site": "gov.ua", "q": {
        "rights": "безоплатна правнича допомога куди звернутися порушення прав", "work": "не виплатили зарплату куди скаржитися Держпраці",
        "fraud": "мене ошукали шахраї куди звернутися заява кіберполіція", "trust": "перевірити компанію або ФОП у реєстрі", "help": "соціальна допомога як оформити куди звернутися",
        "mind": "безкоштовна психологічна допомога гаряча лінія", "danger": "домашнє насильство куди звернутися гаряча лінія притулок", "docs": "як оформити документи офіційний сайт перелік документів",
        "people": "спільнота за інтересами волонтери поруч"}, "to": {
        "rights": [("Безоплатна правнича допомога", "https://legalaid.gov.ua/", "0 800 213 103"), ("Уповноважений Верховної Ради з прав людини", "https://ombudsman.gov.ua/", "1678")],
        "work": [("Державна служба з питань праці", "https://dsp.gov.ua/", ""), ("Безоплатна правнича допомога", "https://legalaid.gov.ua/", "0 800 213 103")],
        "fraud": [("Кіберполіція: подати звернення", "https://ticket.cyberpolice.gov.ua/", "0 800 505 170")],
        "trust": [("Єдиний державний реєстр юридичних осіб та ФОП", "https://usr.minjust.gov.ua/", "")],
        "help": [("Дія: державні послуги", "https://diia.gov.ua/", ""), ("UNHCR Help Ukraine", "https://help.unhcr.org/ukraine/", "")],
        "mind": [("Lifeline Ukraine", "https://lifelineukraine.com/", "7333")],
        "danger": [("Поліція", "", "102"), ("Урядова гаряча лінія", "", "1547")],
        "docs": [("Дія: державні послуги", "https://diia.gov.ua/", ""), ("Державна міграційна служба", "https://dmsu.gov.ua/", "")]}},
    "RU": {"n": ("Россия", "Росія", "Russia"), "em": "112", "site": "gov.ru", "q": {
        "rights": "бесплатная юридическая помощь куда обратиться нарушение прав", "work": "не выплатили зарплату жалоба в трудовую инспекцию",
        "fraud": "обманули мошенники куда обратиться заявление в полицию", "trust": "проверить компанию по ИНН ЕГРЮЛ", "help": "социальная помощь как оформить куда обратиться",
        "mind": "бесплатная психологическая помощь телефон доверия", "danger": "домашнее насилие куда обратиться кризисный центр", "docs": "как оформить документы официальный сайт список документов",
        "people": "сообщество по интересам волонтёры рядом"}, "to": {
        "rights": [("Уполномоченный по правам человека", "https://ombudsmanrf.org/", "")],
        "work": [("Онлайнинспекция.рф (Роструд)", "https://xn--80akibcicpdbetz7e2g.xn--p1ai/", "")],
        "fraud": [("МВД России: приём обращений", "https://xn--b1aew.xn--p1ai/", "102")],
        "trust": [("Реестр ЕГРЮЛ и ЕГРИП", "https://egrul.nalog.ru/", "")],
        "help": [("Госуслуги", "https://www.gosuslugi.ru/", "")],
        "mind": [("Психологическая помощь МЧС", "https://psi.mchs.gov.ru/", "+7 495 989-50-50")],
        "danger": [("Полиция", "", "102")],
        "docs": [("Госуслуги", "https://www.gosuslugi.ru/", "")]}},
    "US": {"n": ("США", "США", "United States"), "em": "911", "site": "gov", "q": {
        "rights": "free legal aid near me civil rights complaint", "work": "employer didn't pay my wages how to file a complaint",
        "fraud": "I was scammed what to do report fraud", "trust": "how to check if a company is legitimate state business registry", "help": "help with food rent and bills near me",
        "mind": "free mental health support hotline", "danger": "domestic violence help hotline shelter near me", "docs": "required documents official government site how to apply",
        "people": "local community groups volunteering near me"}, "to": {
        "rights": [("LawHelp: free legal aid by state", "https://www.lawhelp.org/", ""), ("USA.gov: legal aid", "https://www.usa.gov/legal-aid", "")],
        "work": [("Department of Labor, Wage and Hour Division", "https://www.dol.gov/agencies/whd", "1-866-487-9243")],
        "fraud": [("Federal Trade Commission: report fraud", "https://reportfraud.ftc.gov/", "")],
        "trust": [("FTC: how to spot a scam", "https://consumer.ftc.gov/scams", "")],
        "help": [("211: food, housing, bills", "https://www.211.org/", "211")],
        "mind": [("988 Suicide & Crisis Lifeline", "https://988lifeline.org/", "988")],
        "danger": [("National Domestic Violence Hotline", "https://www.thehotline.org/", "1-800-799-7233")],
        "docs": [("USA.gov", "https://www.usa.gov/", "")]}},
    "DE": {"n": ("Германия", "Німеччина", "Germany"), "em": "112", "site": "bund.de", "q": {
        "rights": "kostenlose Rechtsberatung Beratungshilfe Amtsgericht", "work": "Arbeitgeber zahlt Lohn nicht was tun Beratung",
        "fraud": "Betrug Anzeige erstatten online Polizei", "trust": "Firma überprüfen Handelsregister Impressum", "help": "Sozialberatung kostenlos in der Nähe",
        "mind": "kostenlose psychologische Hilfe Krisentelefon", "danger": "häusliche Gewalt Hilfe Frauenhaus Beratungsstelle", "docs": "welche Unterlagen brauche ich Antrag Behörde",
        "people": "Verein Ehrenamt Nachbarschaft in der Nähe"}, "to": {
        "rights": [("Antidiskriminierungsstelle des Bundes", "https://www.antidiskriminierungsstelle.de/", "0800 546 546 5")],
        "work": [("Faire Integration", "https://www.faire-integration.de/", ""), ("Faire Mobilität", "https://www.faire-mobilitaet.de/", "")],
        "fraud": [("Polizei", "https://www.polizei.de/", "110")],
        "trust": [("Handelsregister", "https://www.handelsregister.de/", "")],
        "help": [("Handbook Germany", "https://handbookgermany.de/", "")],
        "mind": [("TelefonSeelsorge", "https://www.telefonseelsorge.de/", "0800 111 0 111")],
        "danger": [("Polizei", "", "110"), ("Hilfetelefon Gewalt gegen Frauen", "https://www.hilfetelefon.de/", "116 016"), ("Hilfetelefon Gewalt an Männern", "", "0800 1239900")],
        "docs": [("Bundesamt für Migration und Flüchtlinge", "https://www.bamf.de/", ""), ("Handbook Germany", "https://handbookgermany.de/", "")]}},
    "FR": {"n": ("Франция", "Франція", "France"), "em": "112", "site": "gouv.fr", "q": {
        "rights": "consultation juridique gratuite point-justice", "work": "salaire impayé que faire inspection du travail",
        "fraud": "victime d'une arnaque que faire porter plainte", "trust": "vérifier une entreprise SIRET", "help": "aide alimentaire logement d'urgence près de chez moi",
        "mind": "aide psychologique gratuite numéro d'écoute", "danger": "violences conjugales aide numéro hébergement", "docs": "démarches pièces à fournir site officiel",
        "people": "association bénévolat près de chez moi"}, "to": {
        "rights": [("Point-justice", "https://www.justice.fr/", "3039"), ("Défenseur des droits", "https://www.defenseurdesdroits.fr/", "09 69 39 00 00")],
        "work": [("Code du travail numérique", "https://code.travail.gouv.fr/", "")],
        "fraud": [("17Cyber", "https://17cyber.gouv.fr/", "")],
        "trust": [("Annuaire des entreprises", "https://annuaire-entreprises.data.gouv.fr/", "")],
        "help": [("Soliguide", "https://soliguide.fr/", ""), ("Hébergement d'urgence", "", "115")],
        "mind": [("Prévention du suicide", "https://3114.fr/", "3114")],
        "danger": [("Police", "", "17"), ("Violences Femmes Info", "", "3919")],
        "docs": [("Service-Public", "https://www.service-public.gouv.fr/", "")]}},
    "PL": {"n": ("Польша", "Польща", "Poland"), "em": "112", "site": "gov.pl", "q": {
        "rights": "nieodpłatna pomoc prawna zapisy", "work": "pracodawca nie wypłacił wynagrodzenia skarga PIP",
        "fraud": "oszustwo internetowe gdzie zgłosić", "trust": "sprawdź firmę KRS CEIDG", "help": "pomoc społeczna MOPS jak uzyskać",
        "mind": "bezpłatna pomoc psychologiczna telefon", "danger": "przemoc domowa pomoc telefon schronienie", "docs": "jakie dokumenty są potrzebne wniosek urząd",
        "people": "wolontariat stowarzyszenie w okolicy"}, "to": {
        "rights": [("Nieodpłatna pomoc prawna", "https://www.gov.pl/web/nieodplatna-pomoc", ""), ("Linia Pomocy Pokrzywdzonym", "", "116 006")],
        "work": [("Państwowa Inspekcja Pracy", "https://www.pip.gov.pl/", "")],
        "fraud": [("CERT Polska: zgłoś incydent", "https://incydent.cert.pl/", "")],
        "trust": [("Krajowy Rejestr Sądowy", "https://wyszukiwarka-krs.ms.gov.pl/", "")],
        "help": [("Gov.pl", "https://www.gov.pl/", "")],
        "mind": [("Centrum Wsparcia", "https://centrumwsparcia.pl/", "800 70 2222")],
        "danger": [("Niebieska Linia", "", "800 120 002")],
        "docs": [("Urząd do Spraw Cudzoziemców", "https://www.gov.pl/web/udsc", "")]}},
    "GB": {"n": ("Великобритания", "Велика Британія", "United Kingdom"), "em": "999", "site": "gov.uk", "q": {
        "rights": "free legal advice near me discrimination help", "work": "employer hasn't paid my wages what can I do",
        "fraud": "I've been scammed what to do report fraud", "trust": "check a company Companies House", "help": "help with food rent and bills local council",
        "mind": "free mental health helpline", "danger": "domestic abuse helpline refuge near me", "docs": "what documents do I need to apply gov.uk",
        "people": "local community groups volunteering near me"}, "to": {
        "rights": [("Citizens Advice", "https://www.citizensadvice.org.uk/", ""), ("Equality Advisory & Support Service", "https://www.equalityadvisoryservice.com/", "")],
        "work": [("Acas", "https://www.acas.org.uk/", "0300 123 1100")],
        "fraud": [("Report Fraud", "https://www.reportfraud.police.uk/", "0300 123 2040")],
        "trust": [("Companies House", "https://find-and-update.company-information.service.gov.uk/", "")],
        "help": [("Citizens Advice", "https://www.citizensadvice.org.uk/", "")],
        "mind": [("Samaritans", "https://www.samaritans.org/", "116 123")],
        "danger": [("National Domestic Abuse Helpline", "https://www.nationaldahelpline.org.uk/", "0808 2000 247")],
        "docs": [("GOV.UK", "https://www.gov.uk/", "")]}},
}
# Для любой страны: международные справочники, где страну выбирают из списка
WORLD = {"rights": [("GANHRI", "https://ganhri.org/membership/", 0)], "fraud": [("econsumer.gov", "https://econsumer.gov/", 1)], "trust": [("ICANN Lookup", "https://lookup.icann.org/", 2)],
         "mind": [("Find A Helpline", "https://findahelpline.com/", 3)], "danger": [("Find A Helpline", "https://findahelpline.com/", 3)],
         "help": [("UNHCR Help", "https://help.unhcr.org/", 4)], "docs": [("UNHCR Help", "https://help.unhcr.org/", 4)]}

# Тема: название · как начать вопрос · запрос для поиска · что рассказать · чего хочу · с чего начать · к кому идти · что спросить первым
T = {
    "ru": {
        "title": "Как правильно задать вопрос поиску и ИИ и куда обратиться за помощью · JoyDAO",
        "desc": "Выберите, что случилось и в какой вы стране. Справочник составит запрос для Google, вопрос для ИИ и подскажет, куда обратиться: права, работа, мошенники, помощь, документы.",
        "h1": "Как спросить, чтобы найти ответ",
        "lead": "Бывает, что помощь есть, а какими словами её искать, непонятно. Выберите, что случилось и где вы живёте. Справочник составит запрос для поиска, вопрос для ИИ и подскажет, куда обратиться.",
        "s1": "Что случилось?", "s2": "В какой вы стране?", "other": "Другая страна", "ph": "Напишите страну",
        "s3": "Расскажите подробнее, если хотите", "what": "Что произошло", "want": "Чего вы хотите добиться",
        "priv": "Написанное остаётся в вашем браузере. Имена, номера документов и карт лучше опустить: ИИ они ни к чему.",
        "o1": "Запрос для поиска", "o1b": "Только официальные сайты", "o2": "Вопрос для ИИ", "o3": "Куда обратиться", "ex": "Например", "eg": "Например: ",
        "copy": "Скопировать", "ok": "Скопировано", "open": "Искать в Google", "first": "С чего начать", "who": "Кто этим занимается",
        "ai": "Вставьте в ИИ, которым пользуетесь: ChatGPT, Gemini, Claude. Ответ сверьте с официальным сайтом.",
        "loc": "Запрос на языке страны: так находятся местные службы, а не пересказы.",
        "loc0": "Переведите запрос на язык страны, и найдёте больше местных служб. ИИ тоже подскажет нужные слова.",
        "em": "Если опасность прямо сейчас, звоните {}.", "em0": "Если опасность прямо сейчас, звоните по экстренному номеру вашей страны. В Европейском союзе это 112.",
        "hist": "Если ваш телефон кто-то проверяет, откройте эту страницу с другого устройства или потом удалите её из истории.",
        "any": "Справочники для любой страны", "w": ("учреждения по правам человека во всех регионах мира", "жалоба на продавца из другой страны", "когда создан сайт и кто его зарегистрировал", "линии поддержки в 175 странах", "информация для беженцев по странам"),
        "ask": ["Я живу в стране: {}.", "Что произошло: {}.", "Чего я хочу: {}.", "Объясни простыми словами и по шагам:", "что мне сделать сегодня и что потом",
                "в какую службу обратиться именно в этой стране, со ссылкой на её официальный сайт", "какие нужны документы и какие есть сроки", "какими словами искать это в поиске на языке этой страны",
                "Отвечай по законам и правилам этой страны, которые действуют сейчас, и дай ссылки на источники. Если в чём-то не уверен, так и скажи. Если данных мало, сначала задай мне вопросы."],
        "blank": "[опишите в двух-трёх предложениях: что, когда, где]", "blankc": "[ваша страна]", "blankw": "[какой результат вам нужен]",
        "topics": {
            "rights": ("Нарушают мои права", "Мне кажется, что мои права нарушили", "куда жаловаться нарушение прав бесплатная юридическая помощь", "15 марта в больнице отказались принять меня без прописки", "чтобы меня приняли и объяснили отказ письменно", "Попросите ответ письменно, запишите дату, место и имена, сохраните бумаги и фото.", "Бесплатная юридическая помощь, уполномоченный по правам человека (омбудсмен), суд, профильное ведомство.", "какие мои права здесь затронуты и каким законом они защищены"),
            "work": ("Проблемы на работе", "У меня трудности с работодателем", "не выплатили зарплату куда жаловаться инспекция труда", "работаю без договора, два месяца не платят", "получить деньги и закрыть этот вопрос", "Соберите всё, что подтверждает работу: переписку, график, переводы, фото, имена коллег.", "Инспекция труда, профсоюз, бесплатный юрист, суд.", "что положено работнику в такой ситуации, в том числе если нет договора"),
            "fraud": ("Меня обманули", "Похоже, что меня обманули мошенники", "обманули мошенники что делать куда обратиться", "вчера перевёл деньги за товар, продавец пропал", "вернуть деньги и предупредить других", "Сразу позвоните в банк по номеру на карте и попросите остановить перевод. Сохраните переписку и чеки.", "Ваш банк, полиция, служба защиты потребителей.", "можно ли остановить или вернуть платёж и как это сделать быстро"),
            "trust": ("Можно ли доверять", "Хочу понять, можно ли доверять человеку или компании", "как проверить компанию официальный реестр отзывы", "предлагают работу за границей и просят оплатить документы вперёд", "понять, стоит ли соглашаться", "Возьмите паузу до завтра. Найдите компанию в государственном реестре и позвоните ей по номеру оттуда.", "Государственный реестр компаний, служба защиты потребителей, люди, которые уже имели с ними дело.", "какие признаки в моём рассказе говорят об обмане, а какие о честности"),
            "help": ("Нужна помощь", "Мне нужна помощь с едой, жильём или деньгами", "социальная помощь еда жильё деньги куда обратиться", "остались вдвоём с ребёнком, денег на аренду хватит на неделю", "найти жильё и поддержку на первое время", "Позвоните в социальную службу своего города и спросите, что положено именно вам.", "Социальная служба города, Красный Крест, благотворительные фонды, церкви и общины.", "какая помощь мне положена и какую можно получить быстрее всего"),
            "mind": ("Тяжело на душе", "Мне сейчас тяжело, ищу, с кем поговорить", "бесплатная психологическая помощь телефон доверия", "плохо сплю уже месяц, ничего не радует", "поговорить с человеком, который поймёт", "Позвоните на линию поддержки или скажите близкому: «Мне сейчас тяжело, побудь со мной».", "Линия поддержки, семейный врач, психолог. Живой человек здесь важнее любого ИИ.", "какие бесплатные линии поддержки и службы работают сегодня"),
            "danger": ("Мне угрожают", "Мне угрожают или дома опасно", "домашнее насилие помощь горячая линия убежище", "муж угрожает, боюсь за себя и детей", "оказаться в безопасности", "Уйдите туда, где есть люди, и позвоните в полицию. Предупредите того, кому доверяете.", "Полиция, линия помощи пострадавшим, кризисный центр или убежище.", "как мне сейчас оказаться в безопасности и кто может приехать"),
            "docs": ("Документы и переезд", "Мне нужно оформить документы", "как оформить документы список официальный сайт", "переехал месяц назад, нужен вид на жительство", "собрать всё за один раз и успеть в срок", "Найдите официальный сайт ведомства и список документов на нём. Посреднику платите, только если сами так решили.", "Миграционная служба, консульство вашей страны, городская администрация, центр помощи приезжим.", "какие есть варианты и какой подходит мне"),
            "people": ("Ищу своих людей", "Ищу друзей и единомышленников", "сообщество по интересам волонтёры рядом", "переехал в новый город, никого не знаю, люблю сад и походы", "встретиться вживую в ближайшие две недели", "Выберите одно занятие и придите туда трижды: на третий раз вас уже узнают.", "Клубы по интересам, волонтёры, курсы, общественные сады, библиотека.", "где в моём городе собираются люди с такими интересами")},
        "h2r": "Из чего состоит хороший вопрос",
        "rules": [("Страна и город.", "Законы и службы везде свои. Исследователи Открытого университета Великобритании <a href=\"https://www.open.ac.uk/blogs/news/business-law/we-asked-chatgpt-for-legal-advice-here-are-five-reasons-why-you-shouldnt\" target=\"_blank\" rel=\"nofollow noopener\">спрашивали ИИ о праве</a>: иногда он отвечал британцам по американским законам."),
                  ("Что и когда случилось.", "Два-три предложения, по порядку. «Проблемы с работой» — слишком общо, «не платят с марта» — уже понятно."),
                  ("Чего вы хотите.", "Вернуть деньги, получить документ, поговорить с кем-то. От этого зависит, куда идти."),
                  ("Слова, которыми пишут учреждения.", "В поиске «задолженность по зарплате» найдёт больше официальных страниц, чем «кинули на деньги»."),
                  ("Просьба дать источник.", "Пусть ИИ приведёт ссылку, а вы откройте её и проверьте, что там написано то же самое.")],
        "h2e": "Как вопрос меняет ответ", "bad": "Общий вопрос", "good": "Точный вопрос",
        "pairs": [("Что делать, если нарушают права?", "Живу в Германии, в Кёльне. Хозяин квартиры третий месяц держит залог после выезда. Какой закон об этом и куда идти за бесплатной консультацией?"),
                  ("Кому можно доверять?", "Мне предлагают работу в Польше и просят 300 евро за визу. Как проверить эту фирму по официальному реестру?"),
                  ("Где взять помощь?", "Я в Лионе с ребёнком, денег на еду осталось на два дня. Куда можно прийти сегодня?")],
        "h2c": "Куда обращаться: страны", "cn": "Номера и сайты со временем меняются. Если что-то устарело, найдите службу по названию.", "emn": "Экстренный номер",
        "h2v": "Как проверить ответ",
        "ver": ["Откройте сайт службы сами: наберите адрес или найдите его через поиск, минуя ссылки из писем и сообщений.", "Посмотрите на дату. Правила меняются, и ответ двухлетней давности мог устареть.", "Сравните два источника. Если они расходятся, позвоните в службу и спросите.", "Срок в суде или большие деньги? Покажите ответ живому юристу до того, как действовать."],
        "h2f": "Вопросы",
        "faq": [("Чем поиск отличается от ИИ?", "Поиск показывает страницы, и вы читаете их сами. ИИ отвечает сразу, но может ошибиться уверенным тоном. Удобно так: у ИИ узнать нужные слова и порядок действий, а в поиске найти официальную страницу."),
                ("На каком языке спрашивать?", "ИИ можно спросить на родном. В поиске лучше на языке страны, где вы живёте: местные службы пишут для местных."),
                ("Моей страны нет в списке. Что делать?", "Выберите «Другая страна» и впишите её название. Вопрос для ИИ составится так же, а ниже есть справочники, где страну выбирают из списка."),
                ("Можно ли писать ИИ личные данные?", "Для ответа они ни к чему. Вместо имени напишите «мой начальник», вместо номера паспорта — «паспорт гражданина такой-то страны»."),
                ("Это юридическая консультация?", "Это подсказка, как спросить и куда пойти. Решение по вашему делу подскажет юрист, во многих странах первая консультация для тех, у кого мало денег, ничего не стоит.")],
        "rel": "Ещё по теме"},
    "uk": {
        "title": "Як правильно поставити запитання пошуку та ШІ і куди звернутися по допомогу · JoyDAO",
        "desc": "Оберіть, що сталося і в якій ви країні. Довідник складе запит для Google, запитання для ШІ та підкаже, куди звернутися: права, робота, шахраї, допомога, документи.",
        "h1": "Як запитати, щоб знайти відповідь",
        "lead": "Буває, що допомога є, а якими словами її шукати, незрозуміло. Оберіть, що сталося і де ви живете. Довідник складе запит для пошуку, запитання для ШІ та підкаже, куди звернутися.",
        "s1": "Що сталося?", "s2": "У якій ви країні?", "other": "Інша країна", "ph": "Напишіть країну",
        "s3": "Розкажіть докладніше, якщо хочете", "what": "Що сталося", "want": "Чого ви хочете досягти",
        "priv": "Написане залишається у вашому браузері. Імена, номери документів і карток краще пропустити: ШІ вони ні до чого.",
        "o1": "Запит для пошуку", "o1b": "Лише офіційні сайти", "o2": "Запитання для ШІ", "o3": "Куди звернутися", "ex": "Наприклад", "eg": "Наприклад: ",
        "copy": "Скопіювати", "ok": "Скопійовано", "open": "Шукати в Google", "first": "З чого почати", "who": "Хто цим займається",
        "ai": "Вставте в ШІ, яким користуєтеся: ChatGPT, Gemini, Claude. Відповідь звірте з офіційним сайтом.",
        "loc": "Запит мовою країни: так знаходяться місцеві служби, а не перекази.",
        "loc0": "Перекладіть запит мовою країни, і знайдете більше місцевих служб. ШІ теж підкаже потрібні слова.",
        "em": "Якщо небезпека просто зараз, телефонуйте {}.", "em0": "Якщо небезпека просто зараз, телефонуйте на екстрений номер вашої країни. У Європейському Союзі це 112.",
        "hist": "Якщо ваш телефон хтось перевіряє, відкрийте цю сторінку з іншого пристрою або потім видаліть її з історії.",
        "any": "Довідники для будь-якої країни", "w": ("установи з прав людини в усіх регіонах світу", "скарга на продавця з іншої країни", "коли створено сайт і хто його зареєстрував", "лінії підтримки у 175 країнах", "інформація для біженців за країнами"),
        "ask": ["Я живу в країні: {}.", "Що сталося: {}.", "Чого я хочу: {}.", "Поясни простими словами й покроково:", "що мені зробити сьогодні і що потім",
                "до якої служби звернутися саме в цій країні, з посиланням на її офіційний сайт", "які потрібні документи і які є строки", "якими словами шукати це в пошуку мовою цієї країни",
                "Відповідай за законами й правилами цієї країни, які діють зараз, і дай посилання на джерела. Якщо в чомусь не впевнений, так і скажи. Якщо даних мало, спершу постав мені запитання."],
        "blank": "[опишіть двома-трьома реченнями: що, коли, де]", "blankc": "[ваша країна]", "blankw": "[який результат вам потрібен]",
        "topics": {
            "rights": ("Порушують мої права", "Мені здається, що мої права порушили", "куди скаржитися порушення прав безоплатна правнича допомога", "15 березня в лікарні відмовилися прийняти мене без прописки", "щоб мене прийняли і пояснили відмову письмово", "Попросіть відповідь письмово, запишіть дату, місце й імена, збережіть папери та фото.", "Безоплатна правнича допомога, уповноважений з прав людини (омбудсман), суд, профільне відомство.", "які мої права тут зачеплено і яким законом їх захищено"),
            "work": ("Проблеми на роботі", "У мене труднощі з роботодавцем", "не виплатили зарплату куди скаржитися інспекція праці", "працюю без договору, два місяці не платять", "отримати гроші й закрити це питання", "Зберіть усе, що підтверджує роботу: листування, графік, перекази, фото, імена колег.", "Інспекція праці, профспілка, безоплатний юрист, суд.", "що належить працівникові в такій ситуації, зокрема якщо немає договору"),
            "fraud": ("Мене ошукали", "Схоже, що мене ошукали шахраї", "ошукали шахраї що робити куди звернутися", "учора переказав гроші за товар, продавець зник", "повернути гроші й попередити інших", "Одразу зателефонуйте в банк за номером на картці й попросіть зупинити переказ. Збережіть листування та чеки.", "Ваш банк, поліція, служба захисту споживачів.", "чи можна зупинити або повернути платіж і як це зробити швидко"),
            "trust": ("Чи можна довіряти", "Хочу зрозуміти, чи можна довіряти людині або компанії", "як перевірити компанію офіційний реєстр відгуки", "пропонують роботу за кордоном і просять оплатити документи наперед", "зрозуміти, чи варто погоджуватися", "Візьміть паузу до завтра. Знайдіть компанію в державному реєстрі й зателефонуйте їй за номером звідти.", "Державний реєстр компаній, служба захисту споживачів, люди, які вже мали з ними справу.", "які ознаки в моїй розповіді свідчать про обман, а які про чесність"),
            "help": ("Потрібна допомога", "Мені потрібна допомога з їжею, житлом або грошима", "соціальна допомога їжа житло гроші куди звернутися", "залишилися вдвох із дитиною, грошей на оренду вистачить на тиждень", "знайти житло й підтримку на перший час", "Зателефонуйте до соціальної служби свого міста й запитайте, що належить саме вам.", "Соціальна служба міста, Червоний Хрест, благодійні фонди, церкви та громади.", "яка допомога мені належить і яку можна отримати найшвидше"),
            "mind": ("Важко на душі", "Мені зараз важко, шукаю, з ким поговорити", "безкоштовна психологічна допомога телефон довіри", "погано сплю вже місяць, нічого не тішить", "поговорити з людиною, яка зрозуміє", "Зателефонуйте на лінію підтримки або скажіть близькій людині: «Мені зараз важко, побудь зі мною».", "Лінія підтримки, сімейний лікар, психолог. Жива людина тут важливіша за будь-який ШІ.", "які безкоштовні лінії підтримки та служби працюють сьогодні"),
            "danger": ("Мені погрожують", "Мені погрожують або вдома небезпечно", "домашнє насильство допомога гаряча лінія притулок", "чоловік погрожує, боюся за себе й дітей", "опинитися в безпеці", "Ідіть туди, де є люди, і зателефонуйте в поліцію. Попередьте того, кому довіряєте.", "Поліція, лінія допомоги постраждалим, кризовий центр або притулок.", "як мені зараз опинитися в безпеці і хто може приїхати"),
            "docs": ("Документи й переїзд", "Мені потрібно оформити документи", "як оформити документи перелік офіційний сайт", "переїхав місяць тому, потрібна посвідка на проживання", "зібрати все за один раз і встигнути вчасно", "Знайдіть офіційний сайт відомства і перелік документів на ньому. Посереднику платіть, лише якщо самі так вирішили.", "Міграційна служба, консульство вашої країни, міська адміністрація, центр допомоги приїжджим.", "які є варіанти і який підходить мені"),
            "people": ("Шукаю своїх людей", "Шукаю друзів та однодумців", "спільнота за інтересами волонтери поруч", "переїхав у нове місто, нікого не знаю, люблю сад і походи", "зустрітися наживо протягом двох тижнів", "Оберіть одне заняття і прийдіть туди тричі: на третій раз вас уже впізнають.", "Клуби за інтересами, волонтери, курси, громадські сади, бібліотека.", "де в моєму місті збираються люди з такими інтересами")},
        "h2r": "З чого складається добре запитання",
        "rules": [("Країна й місто.", "Закони та служби всюди свої. Дослідники Відкритого університету Великої Британії <a href=\"https://www.open.ac.uk/blogs/news/business-law/we-asked-chatgpt-for-legal-advice-here-are-five-reasons-why-you-shouldnt\" target=\"_blank\" rel=\"nofollow noopener\">запитували ШІ про право</a>: іноді він відповідав британцям за американськими законами."),
                  ("Що і коли сталося.", "Два-три речення, по порядку. «Проблеми з роботою» — надто загально, «не платять з березня» — уже зрозуміло."),
                  ("Чого ви хочете.", "Повернути гроші, отримати документ, поговорити з кимось. Від цього залежить, куди йти."),
                  ("Слова, якими пишуть установи.", "У пошуку «заборгованість із зарплати» знайде більше офіційних сторінок, ніж «кинули на гроші»."),
                  ("Прохання дати джерело.", "Нехай ШІ наведе посилання, а ви відкрийте його й перевірте, чи написано там те саме.")],
        "h2e": "Як запитання змінює відповідь", "bad": "Загальне запитання", "good": "Точне запитання",
        "pairs": [("Що робити, якщо порушують права?", "Живу в Німеччині, у Кельні. Власник квартири третій місяць тримає заставу після виїзду. Який закон про це і куди йти по безоплатну консультацію?"),
                  ("Кому можна довіряти?", "Мені пропонують роботу в Польщі й просять 300 євро за візу. Як перевірити цю фірму за офіційним реєстром?"),
                  ("Де взяти допомогу?", "Я в Ліоні з дитиною, грошей на їжу лишилося на два дні. Куди можна прийти сьогодні?")],
        "h2c": "Куди звертатися: країни", "cn": "Номери та сайти з часом змінюються. Якщо щось застаріло, знайдіть службу за назвою.", "emn": "Екстрений номер",
        "h2v": "Як перевірити відповідь",
        "ver": ["Відкрийте сайт служби самі: наберіть адресу або знайдіть її через пошук, оминаючи посилання з листів і повідомлень.", "Подивіться на дату. Правила змінюються, і відповідь дворічної давності могла застаріти.", "Порівняйте два джерела. Якщо вони розходяться, зателефонуйте до служби й запитайте.", "Строк у суді чи великі гроші? Покажіть відповідь живому юристу, перш ніж діяти."],
        "h2f": "Запитання",
        "faq": [("Чим пошук відрізняється від ШІ?", "Пошук показує сторінки, і ви читаєте їх самі. ШІ відповідає одразу, але може помилитися впевненим тоном. Зручно так: у ШІ дізнатися потрібні слова й порядок дій, а в пошуку знайти офіційну сторінку."),
                ("Якою мовою запитувати?", "ШІ можна запитати рідною. У пошуку краще мовою країни, де ви живете: місцеві служби пишуть для місцевих."),
                ("Моєї країни немає у списку. Що робити?", "Оберіть «Інша країна» і впишіть її назву. Запитання для ШІ складеться так само, а нижче є довідники, де країну обирають зі списку."),
                ("Чи можна писати ШІ особисті дані?", "Для відповіді вони ні до чого. Замість імені напишіть «мій керівник», замість номера паспорта — «паспорт громадянина такої-то країни»."),
                ("Це юридична консультація?", "Це підказка, як запитати і куди піти. Рішення у вашій справі підкаже юрист, у багатьох країнах перша консультація для тих, у кого мало грошей, нічого не коштує.")],
        "rel": "Ще за темою"},
    "en": {
        "title": "How to ask Google or AI the right question and where to get help · JoyDAO",
        "desc": "Choose what happened and which country you're in. You'll get a search query, a question for AI and the places to contact: rights, work, scams, support, documents.",
        "h1": "How to ask so you find an answer",
        "lead": "Sometimes help exists, but you don't know what words to search for. Choose what happened and where you live. This guide will write a search query and a question for AI, and show you where to turn.",
        "s1": "What happened?", "s2": "Which country are you in?", "other": "Another country", "ph": "Type your country",
        "s3": "Add details if you like", "what": "What happened", "want": "What you want to achieve",
        "priv": "What you type stays in your browser. Leave out names, ID and card numbers: AI can answer without them.",
        "o1": "Search query", "o1b": "Official sites only", "o2": "Question for AI", "o3": "Where to turn", "ex": "For example", "eg": "For example: ",
        "copy": "Copy", "ok": "Copied", "open": "Search on Google", "first": "Start with this", "who": "Who deals with it",
        "ai": "Paste it into the AI you use: ChatGPT, Gemini, Claude. Then check the answer against an official site.",
        "loc": "This query is in the country's own language, which is how you find local services.",
        "loc0": "Translate the query into the country's language to find more local services. AI can suggest the right words too.",
        "em": "If you're in danger right now, call {}.", "em0": "If you're in danger right now, call your country's emergency number. In the European Union it's 112.",
        "hist": "If someone checks your phone, open this page on another device or remove it from your history afterwards.",
        "any": "Directories for any country", "w": ("human rights institutions in every region of the world", "complaints about a seller in another country", "when a website was created and who registered it", "support lines in 175 countries", "information for refugees by country"),
        "ask": ["I live in this country: {}.", "What happened: {}.", "What I want: {}.", "Explain in plain words, step by step:", "what I should do today and what comes next",
                "which service to contact in this particular country, with a link to its official website", "which documents I need and what deadlines apply", "which words to search for in this country's language",
                "Answer according to the laws and rules in force in this country now, and link to your sources. If you're unsure about something, say so. If you need more information, ask me questions first."],
        "blank": "[describe it in two or three sentences: what, when, where]", "blankc": "[your country]", "blankw": "[the result you need]",
        "topics": {
            "rights": ("My rights are being violated", "I think my rights have been violated", "where to complain rights violation free legal aid", "on 15 March a hospital refused to admit me because I had no registered address", "to be admitted and get the refusal explained in writing", "Ask for a written answer, note the date, place and names, and keep papers and photos.", "Free legal aid, the human rights ombudsman, the courts, the agency in charge.", "which of my rights are affected and which law protects them"),
            "work": ("Trouble at work", "I'm having trouble with my employer", "employer didn't pay wages where to complain labour inspectorate", "I work without a contract and haven't been paid for two months", "to get my money and settle this", "Gather everything that proves you worked: messages, schedules, transfers, photos, colleagues' names.", "The labour inspectorate, a trade union, a free lawyer, the courts.", "what a worker is entitled to in this situation, including without a contract"),
            "fraud": ("I've been scammed", "It looks like I've been scammed", "I was scammed what to do where to report", "I sent money for an item yesterday and the seller disappeared", "to get my money back and warn others", "Call your bank right away on the number on your card and ask them to stop the payment. Keep messages and receipts.", "Your bank, the police, the consumer protection agency.", "whether the payment can be stopped or refunded and how to do it quickly"),
            "trust": ("Can I trust them?", "I want to know whether I can trust a person or a company", "how to check a company official register reviews", "I've been offered a job abroad and asked to pay for the paperwork in advance", "to decide whether to accept", "Wait until tomorrow. Find the company in the official register and call it on the number listed there.", "The official company register, the consumer protection agency, people who have dealt with them before.", "which signs in my story point to a scam and which point to honesty"),
            "help": ("I need support", "I need help with food, housing or money", "social assistance food housing money where to apply", "I'm on my own with a child and have rent money for one more week", "to find housing and support for the first weeks", "Call your city's social services and ask what you in particular are entitled to.", "City social services, the Red Cross, charities, churches and community groups.", "what support I'm entitled to and what I can get soonest"),
            "mind": ("I'm having a hard time", "I'm having a hard time and looking for someone to talk to", "free mental health support helpline", "I've slept badly for a month and nothing feels good", "to talk to someone who will understand", "Call a support line, or tell someone close: “I'm having a hard time, stay with me for a while.”", "A support line, your family doctor, a psychologist. Here a real person matters more than any AI.", "which free support lines and services are open today"),
            "danger": ("Someone is threatening me", "Someone is threatening me, or my home isn't safe", "domestic violence help hotline shelter", "my husband threatens me, I'm afraid for myself and the children", "to be safe", "Go where there are other people and call the police. Tell someone you trust.", "The police, a victim support line, a crisis centre or shelter.", "how I can get to safety now and who can come to me"),
            "docs": ("Documents and moving", "I need to sort out my documents", "how to apply documents required official site", "I moved a month ago and need a residence permit", "to gather everything in one go and meet the deadline", "Find the agency's official website and the list of documents on it. Pay a middleman only if you've chosen to.", "The immigration service, your country's consulate, the city administration, a centre for newcomers.", "which options I have and which one suits me"),
            "people": ("I'm looking for my people", "I'm looking for friends who share my interests", "local community groups volunteering near me", "I moved to a new city, know nobody here, and like gardening and hiking", "to meet in person within two weeks", "Pick one activity and go three times: by the third visit people will recognise you.", "Hobby clubs, volunteer groups, classes, community gardens, the library.", "where people with these interests meet in my city")},
        "h2r": "What goes into a good question",
        "rules": [("Country and city.", "Laws and services differ from place to place. When researchers at The Open University in the UK <a href=\"https://www.open.ac.uk/blogs/news/business-law/we-asked-chatgpt-for-legal-advice-here-are-five-reasons-why-you-shouldnt\" target=\"_blank\" rel=\"nofollow noopener\">asked AI about the law</a>, it sometimes gave British users answers based on American law."),
                  ("What happened and when.", "Two or three sentences, in order. “Problems at work” is too broad. “Unpaid since March” is clear."),
                  ("What you want.", "Your money back, a document, someone to talk to. Where you should go depends on this."),
                  ("The words officials use.", "Searching for “unpaid wages” finds more official pages than “my boss ripped me off”."),
                  ("A request for sources.", "Have the AI give a link, then open it and check that it says the same thing.")],
        "h2e": "How the question changes the answer", "bad": "Broad question", "good": "Precise question",
        "pairs": [("What do I do if my rights are violated?", "I live in Cologne, Germany. My landlord has kept my deposit for three months since I moved out. Which law covers this and where can I get free advice?"),
                  ("Who can I trust?", "I've been offered a job in Poland and asked for 300 euros for the visa. How do I check this company in the official register?"),
                  ("Where can I get help?", "I'm in Lyon with a child and have food money for two days. Where can I go today?")],
        "h2c": "Where to turn, by country", "cn": "Numbers and websites change over time. If something is out of date, search for the service by name.", "emn": "Emergency number",
        "h2v": "How to check the answer",
        "ver": ["Open the service's website yourself: type the address or find it through search, and skip links from emails and messages.", "Look at the date. Rules change, and a two-year-old answer may be out of date.", "Compare two sources. If they disagree, call the service and ask.", "Is there a court deadline or a lot of money involved? Show the answer to a real lawyer before you act."],
        "h2f": "Questions",
        "faq": [("What's the difference between search and AI?", "Search shows you pages and you read them yourself. AI answers right away but can be wrong while sounding certain. A handy way to combine them: ask AI for the right words and steps, then use search to find the official page."),
                ("Which language should I ask in?", "You can ask AI in your own language. For search, use the language of the country you live in, because local services write for local people."),
                ("My country isn't on the list. What should I do?", "Choose “Another country” and type its name. You'll get a question for AI in the same way, and below there are directories where you pick a country from a list."),
                ("Can I share personal details with AI?", "It can answer without them. Write “my boss” instead of a name, and “a passport of such-and-such country” instead of a passport number."),
                ("Is this legal advice?", "It's a guide to asking and to where you can go. A lawyer can advise on your own case, and in many countries a first consultation costs nothing for people on a low income.")],
        "rel": "More on this"},
}

CSS = """main.r .kt{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:0 0 20px;padding:0;border:0;min-width:0}main.r .kt legend,.kq>label,.ko h3{font-weight:600;font-size:17px;margin:0 0 8px;padding:0}
.kt label{position:relative;display:flex;align-items:center;min-height:48px;padding:8px 14px;border-radius:12px;border:1px solid var(--line);background:#fff;cursor:pointer;font-size:16px;line-height:1.3}.kt input[type=radio]{position:absolute;left:0;top:0;width:1px;height:1px;min-width:0;padding:0;opacity:0;pointer-events:none}
.kt label:hover{border-color:var(--acc)}.kt label:has(:checked){border-color:var(--acc);box-shadow:inset 0 0 0 1px var(--acc);font-weight:600}.kt label:has(:focus-visible){outline:2px solid var(--acc);outline-offset:2px}
.kq{max-width:none!important;gap:0!important;margin-bottom:16px!important}.kq select,.kq input[type=text],.kq textarea{font:inherit;font-size:16px;padding:11px 12px;border-radius:10px;border:1px solid var(--line);background:#fff;width:100%;color:inherit}
.kc{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:16px}.kq details{margin:0}.kq details[open]{gap:4px}.kq details label{font-size:15px}.kq [hidden]{display:none!important}
.ko{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:auto 1fr;gap:16px;margin:0 0 16px;align-items:start}.ko>div{min-width:0;padding:20px;border-radius:18px;background:rgba(255,250,241,.8);box-shadow:inset 0 0 0 1px var(--line)}.ko .ai{grid-row:span 2}.ko h3{margin:0 0 10px}
.ko.u .to{order:-1;grid-column:1/-1}.ko.u .ai{grid-row:auto}.ko .tx{margin:0;padding:12px 14px;border-radius:12px;background:#fff;box-shadow:inset 0 0 0 1px var(--line);white-space:pre-wrap;overflow-wrap:anywhere;font-size:16px;line-height:1.5}
.ko .acts{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 14px}.ko .btn{border:0;cursor:pointer;font:inherit;font-size:15px;padding:10px 16px}.ko .btn.g{background:#fff;color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}.ko .src{margin:6px 0 0}.ko .to p{margin:0 0 10px;font-size:16px}
.kl{list-style:none;padding:0;margin:0}main.r .kl li{padding:8px 0;border-top:1px solid var(--line);font-size:16px;line-height:1.4}.kl a[href^=tel]{white-space:nowrap;font-weight:600}.kem{font-weight:600}
.kd details{margin:0;padding:0;border-bottom:1px solid var(--line)}.kd summary{cursor:pointer;margin:0;padding:10px 0;font-weight:600;font-size:17px}.kd details>:last-child{margin-bottom:16px}
main.r .kp td{width:50%;font-size:16px;line-height:1.5}
@media(max-width:760px){main.r .kt,.ko{grid-template-columns:1fr 1fr}.ko{grid-template-columns:1fr}.kt label{font-size:15px;padding:8px 10px}.ko>div{padding:16px}.kq{padding:16px!important}}@media(max-width:420px){.kc{grid-template-columns:1fr}}"""

JS = r"""(function(){var D=JSON.parse(document.getElementById("k-data").textContent),t=D.t,$=function(i){return document.getElementById(i)},K="jd-sprosit";
 var E=function(x){return String(x).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})},v=function(i){return $(i).value.trim().replace(/[.!\s]+$/,"")};
 var F=function(s,x){return s.replace("{}",function(){return x})};
 function item(x){return "<li>"+(x[1]?'<a href="'+E(x[1])+'" target="_blank" rel="noopener">'+E(x[0])+"</a>":E(x[0]))+(typeof x[2]==="number"?": "+E(t.w[x[2]]):x[2]?' · <a href="tel:'+x[2].replace(/[^+\d]/g,"")+'">'+E(x[2])+"</a>":"")+"</li>"}
 function upd(){var k=document.querySelector("[name=k-t]:checked").value,T=t.topics[k],cc=$("k-cc").value,C=D.cc[cc],own=v("k-own"),name=C?C.n:own,u=D.urgent.indexOf(k)>=0;
  $("k-own").hidden=!!C;try{localStorage.setItem(K,cc)}catch(e){}
  $("k-what").placeholder=t.eg+T[3];$("k-want").placeholder=t.eg+T[4];
  var q=C?C.q[k]:T[2]+(own?" "+own:"");$("k-q").textContent=q;$("k-g").href="https://www.google.com/search?q="+encodeURIComponent(q);
  $("k-of").hidden=!C||k==="people";if(C){$("k-of").href="https://www.google.com/search?q="+encodeURIComponent(q+" site:"+C.site)}$("k-loc").textContent=C?t.loc:t.loc0;
  var a=t.ask;$("k-a").textContent=T[1]+". "+F(a[0],name||t.blankc)+"\n"+F(a[1],v("k-what")||t.blank)+"\n"+F(a[2],v("k-want")||t.blankw)+"\n\n"+a[3]+"\n"+[T[7],a[4],a[5],a[6],a[7]].map(function(x,i){return (i+1)+") "+x}).join("\n")+"\n\n"+a[8];
  var L=(C&&C.to[k]||[]).concat(D.world[k]||[]);
  $("k-to").innerHTML=(u?'<p class="kem">'+E(C?F(t.em,C.em):t.em0)+"</p>":"")+"<p><b>"+E(t.first)+".</b> "+E(T[5])+"</p><p><b>"+E(t.who)+".</b> "+E(T[6])+'</p><ul class="kl">'+L.map(item).join("")+"</ul>"+(k==="danger"?'<p class="src">'+E(t.hist)+"</p>":"");
  $("k-out").className="ko"+(u?" u":"")}
 /* страна: прошлый выбор, иначе по часовому поясу устройства, иначе «Другая страна» */
 var z="";try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||""}catch(e){}
 var g=/^Europe\/(Kyiv|Kiev|Uzhgorod|Zaporozhye)$/.test(z)?"UA":{"Europe/Moscow":"RU","Asia/Yekaterinburg":"RU","Asia/Novosibirsk":"RU","Asia/Vladivostok":"RU","Europe/Samara":"RU","America/New_York":"US","America/Chicago":"US","America/Denver":"US","America/Los_Angeles":"US","Europe/Berlin":"DE","Europe/Paris":"FR","Europe/Warsaw":"PL","Europe/London":"GB"}[z];
 if(g)$("k-cc").value=g;try{var s=localStorage.getItem(K);if(s==="-"||D.cc[s])$("k-cc").value=s}catch(e){}
 var h=location.hash.slice(1),r=h&&document.querySelector('[name=k-t][value="'+h.replace(/[^a-z]/g,"")+'"]');if(r)r.checked=true;
 $("k-form").addEventListener("input",upd);$("k-form").addEventListener("change",upd);
 document.querySelectorAll("[data-copy]").forEach(function(b){b.onclick=function(){var el=$(b.dataset.copy),done=function(){b.textContent=t.ok;setTimeout(function(){b.textContent=t.copy},2000)},
   sel=function(){var g=getSelection(),n=document.createRange();n.selectNodeContents(el);g.removeAllRanges();g.addRange(n);try{if(document.execCommand("copy"))done()}catch(e){}};
   if(navigator.clipboard)navigator.clipboard.writeText(el.textContent).then(done,sel);else sel()}});
 upd()})()"""


def _links(xs, w=()) -> str:
    """Список служб: название-ссылка и телефон (или пояснение для справочников WORLD)."""
    E, out = html.escape, ""
    for n, u, x in xs:
        a = f'<a href="{E(u)}" target="_blank" rel="noopener">{E(n)}</a>' if u else E(n)
        tel = "".join(c for c in x if c.isdigit() or c == "+") if isinstance(x, str) else ""
        more = ": " + E(w[x]) if isinstance(x, int) else f' · <a href="tel:{tel}">{E(x)}</a>' if x else ""
        out += f"<li>{a}{more}</li>"
    return f'<ul class="kl">{out}</ul>'


def page(req: Request) -> HTMLResponse:
    lang = req.scope.get("jd_lang", "ru")
    t, i, E = T[lang], ("ru", "uk", "en").index(lang), html.escape
    url = landing.SITE + PATH  # /uk/ и /en/ в canonical и og:url подставит i18n_web.page
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": t["h1"], "description": t["desc"], "inLanguage": lang, "image": landing.absu("/img/og-joydao2.jpg"),
           "mainEntityOfPage": url if lang == "ru" else f"{landing.SITE}/{lang}{PATH}", "publisher": {"@type": "Organization", "name": "JoyDAO", "url": landing.SITE + "/"}},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in t["faq"]]}]
    js = lambda x: json.dumps(x, ensure_ascii=False).replace("</", "<\\/")
    data = {"t": {k: t[k] for k in ("topics", "ask", "blank", "blankc", "blankw", "eg", "w", "loc", "loc0", "em", "em0", "hist", "first", "who", "copy", "ok")}, "urgent": URGENT, "world": WORLD,
            "cc": {k: {**c, "n": c["n"][i]} for k, c in CC.items()}}
    topics = "".join(f'<label><input type="radio" name="k-t" value="{k}"{" checked" if not n else ""}>{E(t["topics"][k][0])}</label>' for n, k in enumerate(TOPICS))
    opts = "".join(f'<option value="{k}">{E(c["n"][i])}</option>' for k, c in CC.items()) + f'<option value="-" selected>{E(t["other"])}</option>'
    rules = "".join(f"<li><b>{E(a)}</b> {b}</li>" for a, b in t["rules"])
    pairs = "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td></tr>" for a, b in t["pairs"])
    lands = "".join(f'<details><summary>{E(c["n"][i])}</summary><p>{E(t["emn"])}: <b>{c["em"]}</b></p>'
                    + "".join(f'<p><b>{E(t["topics"][k][0])}</b></p>{_links(c["to"][k])}' for k in TOPICS if k in c["to"]) + "</details>" for c in CC.values())
    seen = {n: (n, u, x) for xs in WORLD.values() for n, u, x in xs}
    lands += f'<details open><summary>{E(t["any"])}</summary>{_links(seen.values(), t["w"])}</details>'
    faq = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in t["faq"])
    return HTMLResponse(f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(t["title"])}</title><meta name="description" content="{E(t["desc"])}"><link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{E(t["h1"])}"><meta property="og:description" content="{E(t["desc"])}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{landing.absu("/img/og-joydao2.jpg")}"><meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{js(ld)}</script>
{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{pages.CSS}{CSS}</style></head><body>
{landing.header(PATH)}
<main class="r" translate="no"><h1>{E(t["h1"])}</h1><p class="lead">{E(t["lead"])}</p>
<form class="gen kq" id="k-form" onsubmit="return false"><fieldset class="kt"><legend>{E(t["s1"])}</legend>{topics}</fieldset>
<label for="k-cc">{E(t["s2"])}</label><div class="kc"><select id="k-cc">{opts}</select><input type="text" id="k-own" maxlength="60" placeholder="{E(t["ph"])}" aria-label="{E(t["ph"])}" hidden></div>
<details><summary>{E(t["s3"])}</summary><label for="k-what">{E(t["what"])}</label><textarea id="k-what" rows="3" maxlength="800"></textarea>
<label for="k-want">{E(t["want"])}</label><input type="text" id="k-want" maxlength="200"><p class="src">{E(t["priv"])}</p></details></form>
<div class="ko" id="k-out"><div><h3>{E(t["o1"])}</h3><p class="tx" id="k-q"></p><p class="acts"><a class="btn" id="k-g" target="_blank" rel="noopener" href="https://www.google.com/">{E(t["open"])}</a><a class="btn g" id="k-of" target="_blank" rel="noopener" href="https://www.google.com/">{E(t["o1b"])}</a><button type="button" class="btn g" data-copy="k-q">{E(t["copy"])}</button></p><p class="src" id="k-loc"></p></div>
<div class="ai"><h3>{E(t["o2"])}</h3><p class="tx" id="k-a"></p><p class="acts"><button type="button" class="btn" data-copy="k-a">{E(t["copy"])}</button></p><p class="src">{E(t["ai"])}</p></div>
<div class="to" aria-live="polite"><h3>{E(t["o3"])}</h3><div id="k-to"></div></div></div>
<script type="application/json" id="k-data">{js(data)}</script><script>{JS}</script>
<h2>{E(t["h2r"])}</h2><ol>{rules}</ol>
<h2>{E(t["h2e"])}</h2><table class="kp"><thead><tr><th>{E(t["bad"])}</th><th>{E(t["good"])}</th></tr></thead><tbody>{pairs}</tbody></table>
<h2>{E(t["h2v"])}</h2><ul>{"".join(f"<li>{E(x)}</li>" for x in t["ver"])}</ul>
<h2>{E(t["h2c"])}</h2><p>{E(t["cn"])}</p><div class="kd">{lands}</div>
<h2>{E(t["h2f"])}</h2>{faq}{pages.rel("kak-sprosit", t["rel"])}</main>
<footer><div class="w"><span>JoyDAO</span><a class="sp" href="/nunu?to=map">На карту →</a></div></footer>{landing.tg_js()}</body></html>""")
