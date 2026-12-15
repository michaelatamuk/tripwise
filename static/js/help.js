/* P5-6 localized Help center (EN / RU / HE / ZH) */
(function () {
  const HELP = {
    en: {
      title: "Help center",
      intro: "A short guide to planning a trip, using it offline and keeping your data private.",
      langLabel: "Help language",
      sections: [
        { h: "Start in one click", p: "On the first screen press Preview a finished trip to open the 5-day Barcelona & Costa Brava example. My Trips → Load demo opens the same trip again. You can also fill in travelers, budget, preferences and let the planner build a new trip." },
        { h: "Open Today while traveling", p: "Manage trip (extra card) → Open Today shows the current day with Now / Next stops, flight status, a transit note for the day, and travel legs labelled Estimate or Live. Use Rain, Flight delay, Skip walking or Cut cost to preview a change; Apply day change updates the plan, and Undo reverts it." },
        { h: "Take it offline", p: "Trip Tools → Download Offline Pack saves one self-contained HTML file with your itinerary, confirmations, phrases, packing list and a schematic route. The app itself keeps the last opened trip and cached pages so it reopens after going offline." },
        { h: "Calendar, booking and prices", p: "Calendar sync imports .ics calendar text, matches events to confirmations or flight numbers and only changes times after you press Apply. Book with provider opens the provider site with your dates prefilled; TripWise never stores card details. Live prices stay estimates until provider keys are connected." },
        { h: "Change plans safely", p: "Change My Trip, Review, Optimize plan and Calendar sync all show a preview first. Nothing changes until Apply, and revisions can be undone. Route and carbon numbers are estimates based on saved coordinates and straight-line distance, not live traffic." },
        { h: "Languages, currency and units", p: "Settings → Language switches between English, Русский, עברית (right-to-left) and 简体中文 immediately. Settings → Distance units switches km/mi. Budget currency uses an offline FX reference snapshot, not live exchange rates." },
        { h: "Accounts and privacy", p: "TripWise works locally without an account. Signing in, trip groups, comments, votes, expense splitting and sync are optional and stay on your server or machine. Feedback is stored locally only. Back up or restore everything in Settings → Data & privacy." }
      ],
      note: "Change the interface language in Settings → Language. Some detailed notes and AI answers may still be in English."
    },
    ru: {
      title: "Справка",
      intro: "Короткое руководство: как планировать поездку, пользоваться ею без интернета и сохранять данные приватными.",
      langLabel: "Язык справки",
      sections: [
        { h: "Начать в один клик", p: "На первом экране нажмите «Посмотреть готовую поездку» — откроется пример «Барселона и Коста-Брава» на 5 дней. В «Моих поездках» кнопка загрузки демо открывает ту же поездку. Можно также заполнить путешественников, бюджет и предпочтения, чтобы спланировать новую поездку." },
        { h: "Открыть «Сегодня» в дороге", p: "Карточка «Управление поездкой» → «Открыть Сегодня» показывает текущий день: остановки «Сейчас / Далее», статус рейса, заметку о транспорте и переезды с метками «Оценка» или «Онлайн». Кнопки «Дождь», «Задержка рейса», «Меньше ходьбы» и «Сократить расходы» показывают предпросмотр изменения; «Применить изменение дня» обновляет план, «Отменить» возвращает как было." },
        { h: "Взять с собой офлайн", p: "Trip Tools → «Скачать офлайн-пакет» сохраняет один автономный HTML-файл с маршрутом, подтверждениями, фразами, списком вещей и схемой маршрута. Само приложение хранит последнюю открытую поездку и страницы, поэтому открывается без интернета." },
        { h: "Календарь, бронирование и цены", p: "«Синхронизация календаря» загружает текст .ics, сверяет события с подтверждениями или номерами рейсов и меняет время только после нажатия «Применить». «Забронировать у поставщика» открывает сайт поставщика с подставленными датами; данные карты TripWise не хранит. Живые цены остаются оценками, пока не подключены ключи поставщиков." },
        { h: "Менять планы безопасно", p: "Изменение поездки, Проверка, «Оптимизировать план» и синхронизация календаря сначала показывают предпросмотр. Ничего не меняется до нажатия «Применить», а изменения можно отменить. Расстояния и углеродный след — оценки по сохранённым координатам и прямой линии, а не живые пробки." },
        { h: "Языки, валюта и единицы", p: "Settings → «Язык» сразу переключает English, Русский, עברית (справа налево) и 简体中文. Settings → «Единицы расстояния» переключает километры/мили. Валюта бюджета пересчитывается по офлайн-справочнику курсов, а не по живым котировкам." },
        { h: "Аккаунт и приватность", p: "TripWise работает локально без аккаунта. Вход, группы поездки, комментарии, голосования, общие расходы и синхронизация — по желанию и остаются на вашем устройстве или сервере. Отзывы хранятся только локально. Резервная копия и восстановление — в Settings → «Данные и конфиденциальность»." }
      ],
      note: "Язык интерфейса меняется в Settings → «Язык». Часть подробных пояснений и ответов ИИ пока может быть на английском."
    },
    he: {
      title: "מרכז עזרה",
      intro: "מדריך קצר לתכנון טיול, שימוש ללא אינטרנט ושמירה על פרטיות הנתונים.",
      langLabel: "שפת העזרה",
      sections: [
        { h: "התחלה בקליק אחד", p: "במסך הראשון לחצו על «תצוגה מקדימה של טיול מוכן» כדי לפתוח את טיול הדוגמה בן 5 הימים בברצלונה ובקוסטה בראווה. ב«הטיולים שלי» אפשר לטעון שוב את אותו טיול. אפשר גם למלא נוסעים, תקציב והעדפות כדי לתכנן טיול חדש." },
        { h: "פתיחת «היום» בזמן הטיול", p: "כרטיס «ניהול הטיול» → «פתיחת היום» מציג את היום הנוכחי עם עצירות «עכשיו / הבא», סטטוס טיסה, הערת תחבורה והערכות נסיעה עם תג «הערכה» או «חי». כפתורי גשם, עיכוב טיסה, פחות הליכה וצמצום עלויות מציגים תצוגה מקדימה; «החל שינוי יום» מעדכן את התוכנית ו«בטל פעולה» מחזיר אותה." },
        { h: "לקחת איתכם לאופליין", p: "Trip Tools → «הורדת חבילת אופליין» שומר קובץ HTML עצמאי אחד עם המסלול, האישורים, המשפטים, רשימת האריזה ומפת מסלול סכמטית. האפליקציה שומרת את הטיול האחרון והעמודים במטמון ולכן נפתחת גם בלי אינטרנט." },
        { h: "יומן, הזמנות ומחירים", p: "«סנכרון יומן» מייבא טקסט .ics, מתאים אירועים למספרי אישור או טיסה ומשנה זמנים רק אחרי לחיצה על «החל». «הזמנה אצל הספק» פותח את אתר הספק עם התאריכים שלכם; TripWise לא שומר פרטי כרטיס. מחירים חיים נשארים הערכות עד לחיבור מפתחות ספקים." },
        { h: "שינוי תוכניות בבטחה", p: "שינוי הטיול, בדיקה, «אופטימיזציית תוכנית» וסנכרון יומן מציגים קודם תצוגה מקדימה. שום דבר לא משתנה לפני «החל», ואפשר לבטל שינויים. מרחקים וטביעת פחמן הם הערכות לפי קואורדינטות ומרחק אווירי, לא תנועה חיה." },
        { h: "שפות, מטבע ויחידות", p: "Settings → «שפה» מחליף מיד בין English, Русский, עברית (מימין לשמאל) ו-简体中文. Settings → «יחידות מרחק» מחליף קילומטרים/מיילים. מטבע התקציב מומר לפי טבלת שערים אופליין, לא לפי שערים חיים." },
        { h: "חשבון ופרטיות", p: "TripWise עובד מקומית בלי חשבון. התחברות, קבוצות טיול, תגובות, הצבעות, חלוקת הוצאות וסנכרון הם אופציונליים ונשארים במכשיר או בשרת שלכם. משוב נשמר מקומית בלבד. גיבוי ושחזור נמצאים ב-Settings → «נתונים ופרטיות»." }
      ],
      note: "אפשר להחליף שפת ממשק ב-Settings → «שפה». חלק מההערות המפורטות ותשובות ה-AI עשויים עדיין להיות באנגלית."
    },
    zh: {
      title: "帮助中心",
      intro: "快速了解如何规划旅行、离线使用以及保护你的数据隐私。",
      langLabel: "帮助语言",
      sections: [
        { h: "一键开始", p: "在首个页面点击「预览一条完整行程」，即可打开 5 天巴塞罗那与布拉瓦海岸示例行程。「我的旅行」中的加载示例也会打开同一条行程。你也可以填写出行人、预算和偏好，让规划器生成新行程。" },
        { h: "旅途中打开「今日」", p: "「管理旅行」卡片 →「打开今日」显示当天内容：当前/下一个停留点、航班状态、当日交通备注，以及标注「估算」或「实时」的出行路段。点击下雨、航班延误、少走路或减少花费可先预览调整；「应用当日调整」更新计划，「撤销」恢复原状。" },
        { h: "离线携带", p: "Trip Tools →「下载离线包」会保存一个独立的 HTML 文件，包含行程、预订确认、常用语、行李清单和示意路线。应用本身会保存最近打开的行程和页面缓存，因此断网后仍可重新打开。" },
        { h: "日历、预订与价格", p: "「日历同步」可导入 .ics 文本，按确认号或航班号匹配事件，只有点击「应用」后才会修改时间。「向供应商预订」会带着日期打开供应商网站；TripWise 不保存银行卡信息。在连接供应商密钥之前，实时价格仍显示为估算。" },
        { h: "安全地修改计划", p: "修改行程、检查、优化计划和日历同步都会先显示预览，点击应用前不会改动任何内容，并可撤销。路线距离和碳足迹是根据已保存坐标和直线距离的估算，不是实时路况。" },
        { h: "语言、货币与单位", p: "Settings →「语言」可在 English、Русский、עברית（从右到左）和简体中文之间立即切换。Settings →「距离单位」可切换公里/英里。预算货币使用离线参考汇率表，不是实时汇率。" },
        { h: "账户与隐私", p: "TripWise 可本地使用，无需账户。登录、旅行小组、评论、投票、费用分摊和同步都是可选的，数据保留在你的设备或服务器上。反馈仅保存在本地。备份与恢复在 Settings →「数据与隐私」中。" }
      ],
      note: "可在 Settings →「语言」中切换界面语言。部分详细说明和 AI 回答可能仍为英文。"
    }
  };
  function _esc(s) { return typeof esc === "function" ? esc(String(s == null ? "" : s)) : String(s == null ? "" : s); }
  function _lang() {
    const loc = typeof getLocale === "function" ? getLocale() : "en";
    return HELP[loc] ? loc : "en";
  }
  function renderHelpModal() {
    const el = document.getElementById("helpContent");
    if (!el) return;
    const loc = _lang();
    const c = HELP[loc];
    const chips = [["en", "English"], ["ru", "Русский"], ["he", "עברית"], ["zh", "简体中文"]]
      .map(([code, label]) => `<button type="button" class="pill help-lang-chip${code === loc ? " selected" : ""}" data-help-lang="${code}" onclick="helpSetLanguage('${code}')" aria-pressed="${code === loc}">${label}</button>`).join("");
    el.innerHTML = `<p class="muted" style="font-size:12.5px;line-height:1.5;margin:0">${_esc(c.intro)}</p>
      <div class="help-lang-row" style="margin:8px 0 10px"><span class="muted" style="font-size:12px;margin-right:6px">${_esc(c.langLabel)}:</span>${chips}</div>
      <div class="help-sections" data-testid="help-sections">${c.sections.map((s, i) => `<section class="help-section" data-testid="help-section"><h4>${i + 1}. ${_esc(s.h)}</h4><p>${_esc(s.p)}</p></section>`).join("")}</div>
      <div class="muted" style="font-size:11.5px;line-height:1.45;margin-top:8px">${_esc(c.note)}</div>`;
  }
  function openHelpModal() {
    openModal("helpModal");
    renderHelpModal();
  }
  function closeHelpModal() { closeModal("helpModal"); }
  function helpSetLanguage(code) {
    if (typeof setLocale === "function") setLocale(code);
    renderHelpModal();
  }
  window.HELP_CONTENT = HELP;
  window.renderHelpModal = renderHelpModal;
  window.openHelpModal = openHelpModal;
  window.closeHelpModal = closeHelpModal;
  window.helpSetLanguage = helpSetLanguage;
})();
