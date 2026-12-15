/* P5-3 i18n framework: English base + Russian, Hebrew (RTL), Simplified Chinese. */
(function () {
  const LOCALE_KEY = "tw_locale";
  const LOCALES = {
    en: { label: "English", dir: "ltr", intl: "en-US" },
    ru: { label: "Русский", dir: "ltr", intl: "ru-RU" },
    he: { label: "עברית", dir: "rtl", intl: "he-IL" },
    zh: { label: "简体中文", dir: "ltr", intl: "zh-CN" },
  };
  const CATALOG = {
    en: {},
    ru: {
      "brand.sub": "ИИ-планировщик поездок",
      "header.myTrips": "Мои поездки",
      "header.settings": "Настройки",
      "header.myTripsTitle": "Мои сохранённые поездки",
      "header.settingsTitle": "Настройки планирования",
      "events.title": "Активность агента",
      "settings.title": "Настройки",
      "settings.language.title": "Язык",
      "settings.language.note": "Интерфейс переключится сразу. Некоторые детали поездки и ответы ИИ пока могут оставаться на английском.",
      "settings.language.preview": "Пример формата даты, числа и валюты",
      "settings.account": "Аккаунт",
      "settings.notifications": "Уведомления",
      "settings.data": "Данные и конфиденциальность",
      "phase.profile": "Путешественники", "phase.budget": "Бюджет", "phase.preferences": "Предпочтения",
      "phase.destinations": "Направления", "phase.flights": "Авиабилеты", "phase.accommodation": "Отели",
      "phase.carrental": "Авто", "phase.attractions": "Достопримечательности", "phase.itinerary": "Маршрут",
      "phase.summary": "Ваша поездка",
      "profile.eyebrow": "Шаг 1 · Путешественники",
      "profile.title": "Кто едет?",
      "profile.desc": "Расскажите о группе, чтобы мы подобрали поездку.",
      "profile.adults": "Взрослых",
      "profile.children": "Детей",
      "profile.childAges": "Возраст детей (через запятую)",
      "profile.origin": "Город вылета",
      "profile.originPh": "например, Париж, Нью-Йорк",
      "profile.specialNeeds": "Особые потребности",
      "profile.specialNeedsPh": "например, доступ без ступеней, вегетарианское питание",
      "profile.continue": "Продолжить →",
      "profile.preview": "Посмотреть готовую поездку",
      "profile.hint": "Хотите сначала осмотреться? Кнопка «Посмотреть готовую поездку» сразу откроет готовый 5-дневный пример «Барселона и Коста-Брава» — ничего настраивать не нужно.",
      "summary.overview": "Обзор",
      "summary.manage": "Управление поездкой",
      "summary.manageTitle": "Управление поездкой",
      "summary.manageSub": "Меняйте планы, проверяйте поездку на проблемы, сверяйте брони и ведите поездку по дням. Обзор остаётся чистым.",
      "summary.backOverview": "Назад к обзору",
      "feedback.button": "Оставить отзыв",
      "feedback.title": "Отзыв о поездке",
      "feedback.prompt": "Насколько полезной была поездка или этот раздел?",
      "feedback.useful": "Полезно",
      "feedback.not_useful": "Не полезно",
      "feedback.commentPh": "Что понравилось или что улучшить? (необязательно)",
      "feedback.send": "Отправить отзыв",
      "feedback.thanks": "Спасибо! Отзыв сохранён только на этом устройстве.",
      "feedback.note": "Отзыв хранится локально на этом устройстве и никуда не отправляется.",
      "a11y.skip": "Перейти к основному содержимому",
      "budget.eyebrow": "Шаг 2 · Бюджет",
      "budget.title": "Какой у вас бюджет?",
      "budget.desc": "Подстроим план под ваши даты и диапазон расходов.",
      "budget.total": "Общий бюджет",
      "budget.currency": "Валюта",
      "budget.checkin": "Заезд",
      "budget.checkout": "Выезд",
      "budget.flex": "Гибкость дат",
      "budget.fxNote": "Цены поставщиков в других валютах пересчитываются в валюту поездки по офлайн-справочнику (не живой курс).",
      "budget.back": "Назад",
      "budget.continue": "Продолжить →",
      "prefs.eyebrow": "Шаг 3 · Предпочтения",
      "prefs.title": "Что вас вдохновляет?",
      "prefs.desc": "Выберите интересы и стиль путешествия.",
      "prefs.interests": "Интересы (можно несколько)",
      "prefs.style": "Стиль путешествия",
      "prefs.priority": "Главный приоритет",
      "prefs.back": "Назад",
      "prefs.discover": "Подобрать направления",
      "prefs.showSample": "Показать пример поездки",
      "help.title": "Справка",
      "help.button": "Справка",
      "tools.title": "Инструменты поездки",
      "tools.sub": "Возьмите поездку с собой, добавьте в календарь, следите за расходами и настройками.",
      "tools.offlinePack": "Скачать офлайн-пакет",
      "tools.addCalendar": "В календарь (.ics)",
      "tools.calendarSync": "Синхронизация календаря",
      "tools.spend": "Учёт расходов",
      "tools.memory": "Для вас — память",
      "tools.saveMemory": "Сохранить воспоминание",
      "tools.optimize": "Оптимизировать план",
      "tools.multicity": "Мульти-город",
      "today.cardTitle": "Сегодня и наблюдение за поездкой",
      "today.cardSub": "Вид на день, перестройка планов (дождь, задержка, меньше ходьбы) и оповещения с управлением временем предпросмотра.",
      "today.open": "Открыть «Сегодня»",
      "today.modalTitle": "Сегодня и наблюдение",
      "today.somethingChanged": "Что-то изменилось?",
      "today.rain": "Дождь",
      "today.flightDelay": "Задержка рейса",
      "today.skipWalking": "Меньше ходьбы",
      "today.cutCost": "Сократить расходы",
      "today.applyDay": "Применить изменение дня",
      "today.discard": "Отклонить",
      "today.undo": "Отменить",
      "today.gettingAround": "Как передвигаться сегодня",
      "today.estimatesOnly": "Только оценки — не живые пробки и расписания",
      "today.estimate": "Оценка",
      "today.live": "Онлайн",
      "today.transitNoteTitle": "Заметка о транспорте на этот день",
      "today.saveNote": "Сохранить заметку",
      "today.flightStatusTitle": "Статус рейса",
      "today.saveFlightStatus": "Сохранить статус рейса",
      "today.flightDelayReplan": "Перестроить день",
      "optimizer.heading": "Оптимизировать план",
      "optimizer.intro": "Посмотрите более удобный порядок остановок на день (время остановок сохраняется) или уберите необязательные платные развлечения, чтобы уложиться в бюджет. Ничего не изменится до нажатия «Применить».",
      "optimizer.dayLabel": "День для проверки маршрута",
      "optimizer.checkRoute": "Проверить порядок маршрута",
      "optimizer.checkBudget": "Проверить сокращение расходов",
      "optimizer.apply": "Применить изменение",
      "mc.heading": "Мульти-город",
      "mc.intro": "Спланируйте поездку по нескольким городам, open-jaw или в одну сторону. TripWise проверит даты и порядок городов и покажет переезды и грубые оценки сезона, толп и углеродного следа.",
      "mc.origin": "Стартовый город",
      "mc.tripType": "Тип поездки",
      "mc.round": "Туда и обратно",
      "mc.openJaw": "Open-jaw (другой город возврата)",
      "mc.oneWay": "В одну сторону",
      "mc.returnCity": "Город возврата",
      "mc.city": "Город",
      "mc.from": "С",
      "mc.to": "До",
      "mc.addStay": "Добавить город",
      "mc.check": "Проверить план",
      "mc.save": "Сохранить план в поездке",
      "mc.feasible": "План выполним",
      "mc.notFeasible": "Пока невыполнимо",
      "mc.season": "Сезон",
      "mc.crowds": "Толпы",
      "mc.carbon": "Углеродный след",
      "mc.remove": "Убрать",
      "handoff.title": "Забронировать у поставщика",
      "handoff.sub": "Откройте сайт поставщика, чтобы проверить цены и забронировать. TripWise не собирает данные карты; переходы сохраняются в локальном журнале на этом устройстве.",
      "handoff.cta": "Забронировать у поставщика ↗",
      "quotes.title": "Живые цены",
      "quotes.refresh": "Обновить живые цены",
      "settings.tripGroup": "Группа поездки",
      "settings.affiliate": "Партнёрские метки бронирования",
      "settings.units": "Единицы расстояния",
    },
    he: {
      "brand.sub": "מתכנן טיולים חכם",
      "header.myTrips": "הטיולים שלי",
      "header.settings": "הגדרות",
      "header.myTripsTitle": "הטיולים השמורים שלי",
      "header.settingsTitle": "הגדרות תכנון",
      "events.title": "פעילות הסוכן",
      "settings.title": "הגדרות",
      "settings.language.title": "שפה",
      "settings.language.note": "הממשק מתחלף מיד. חלק מפרטי הטיול ותשובות ה-AI עשויים עדיין להישאר באנגלית.",
      "settings.language.preview": "תצוגה מקדימה של תאריך, מספר ומטבע",
      "settings.account": "חשבון",
      "settings.notifications": "התראות",
      "settings.data": "נתונים ופרטיות",
      "phase.profile": "נוסעים", "phase.budget": "תקציב", "phase.preferences": "העדפות",
      "phase.destinations": "יעדים", "phase.flights": "טיסות", "phase.accommodation": "מלונות",
      "phase.carrental": "רכב", "phase.attractions": "אטרקציות", "phase.itinerary": "מסלול",
      "phase.summary": "הטיול שלך",
      "profile.eyebrow": "שלב 1 · נוסעים",
      "profile.title": "מי נוסע?",
      "profile.desc": "ספרו לנו על הקבוצה כדי שנתאים את הטיול.",
      "profile.adults": "מספר מבוגרים",
      "profile.children": "מספר ילדים",
      "profile.childAges": "גילאי הילדים (מופרדים בפסיק)",
      "profile.origin": "עיר יציאה",
      "profile.originPh": "למשל פריז, ניו יורק",
      "profile.specialNeeds": "צרכים מיוחדים",
      "profile.specialNeedsPh": "למשל גישה ללא מדרגות, אוכל צמחוני",
      "profile.continue": "המשך →",
      "profile.preview": "תצוגה מקדימה של טיול מוכן",
      "profile.hint": "רוצים רק להתרשם קודם? הכפתור פותח מיד טיול לדוגמה בן 5 ימים בברצלונה ובקוסטה בראווה — בלי שום הגדרה.",
      "summary.overview": "סקירה",
      "summary.manage": "ניהול הטיול",
      "summary.manageTitle": "ניהול הטיול",
      "summary.manageSub": "שנו תוכניות, בדקו בעיות, התאימו אישורים ונהלו את היום־יום. הסקירה נשארת נקייה.",
      "summary.backOverview": "חזרה לסקירה",
      "feedback.button": "שליחת משוב",
      "feedback.title": "משוב על הטיול",
      "feedback.prompt": "עד כמה הטיול או האזור הזה היו שימושיים?",
      "feedback.useful": "שימושי",
      "feedback.not_useful": "לא שימושי",
      "feedback.commentPh": "מה עזר או מה כדאי לשפר? (רשות)",
      "feedback.send": "שליחת המשוב",
      "feedback.thanks": "תודה! המשוב נשמר רק במכשיר הזה.",
      "feedback.note": "המשוב נשמר מקומית במכשיר הזה ואינו נשלח לשום מקום.",
      "a11y.skip": "דלג לתוכן הראשי",
      "budget.eyebrow": "שלב 2 · תקציב",
      "budget.title": "מה התקציב שלכם?",
      "budget.desc": "נתאים את התוכנית לתאריכים ולטווח העלויות שלכם.",
      "budget.total": "תקציב כולל",
      "budget.currency": "מטבע",
      "budget.checkin": "צ׳ק-אין",
      "budget.checkout": "צ׳ק-אאוט",
      "budget.flex": "גמישות תאריכים",
      "budget.fxNote": "מחירי ספקים במטבעות אחרים מומרים למטבע הטיול לפי טבלת שערים אופליין (לא שערים חיים).",
      "budget.back": "חזרה",
      "budget.continue": "המשך →",
      "prefs.eyebrow": "שלב 3 · העדפות",
      "prefs.title": "מה מרגש אתכם?",
      "prefs.desc": "בחרו תחומי עניין וסגנון טיול.",
      "prefs.interests": "תחומי עניין (אפשר כמה)",
      "prefs.style": "סגנון טיול",
      "prefs.priority": "עדיפות ראשית",
      "prefs.back": "חזרה",
      "prefs.discover": "גילוי יעדים",
      "prefs.showSample": "הצגת טיול לדוגמה",
      "help.title": "מרכז עזרה",
      "help.button": "עזרה",
      "tools.title": "כלי הטיול",
      "tools.sub": "קחו את הטיול איתכם, הוסיפו ליומן, עקבו אחר הוצאות והעדפות.",
      "tools.offlinePack": "הורדת חבילת אופליין",
      "tools.addCalendar": "הוספה ליומן (.ics)",
      "tools.calendarSync": "סנכרון יומן",
      "tools.spend": "מעקב הוצאות",
      "tools.memory": "בשבילך — זיכרון",
      "tools.saveMemory": "שמירת זיכרון",
      "tools.optimize": "אופטימיזציית תוכנית",
      "tools.multicity": "תכנון רב-עירוני",
      "today.cardTitle": "היום ומעקב טיול",
      "today.cardSub": "תצוגת היום, תכנון מחדש (גשם, עיכוב, פחות הליכה) והתראות עם שליטה בזמן התצוגה המקדימה.",
      "today.open": "פתיחת היום",
      "today.modalTitle": "היום ומעקב טיול",
      "today.somethingChanged": "משהו השתנה?",
      "today.rain": "גשם",
      "today.flightDelay": "עיכוב טיסה",
      "today.skipWalking": "דלג על הליכה",
      "today.cutCost": "צמצום עלויות היום",
      "today.applyDay": "החל שינוי יום",
      "today.discard": "בטל",
      "today.undo": "בטל פעולה",
      "today.gettingAround": "איך מתניידים היום",
      "today.estimatesOnly": "הערכות בלבד — לא תנועה או לוחות זמנים חיים",
      "today.estimate": "הערכה",
      "today.live": "חי",
      "today.transitNoteTitle": "הערת תחבורה ליום זה",
      "today.saveNote": "שמירת הערה",
      "today.flightStatusTitle": "סטטוס טיסה",
      "today.saveFlightStatus": "שמירת סטטוס טיסה",
      "today.flightDelayReplan": "תכנון מחדש של היום",
      "optimizer.heading": "אופטימיזציית תוכנית",
      "optimizer.intro": "צפו בסדר עצירות יעיל יותר ליום (חלונות הזמן נשמרים) או הסירו אטרקציות בתשלום שאינן חובה כדי להיכנס לתקציב. שום דבר לא משתנה עד הלחיצה על החל.",
      "optimizer.dayLabel": "יום לבדיקת מסלול",
      "optimizer.checkRoute": "בדיקת סדר המסלול",
      "optimizer.checkBudget": "בדיקת קיצוץ תקציב",
      "optimizer.apply": "החל שינוי",
      "mc.heading": "תכנון רב-עירוני",
      "mc.intro": "תכננו טיול בין כמה ערים, Open-jaw או כיוון אחד. TripWise יבדוק תאריכים וסדר ערים ויציג נסיעות והערכות גסות לעונה, עומס וטביעת פחמן.",
      "mc.origin": "עיר מוצא",
      "mc.tripType": "סוג הטיול",
      "mc.round": "הלוך וחזור",
      "mc.openJaw": "Open-jaw (עיר חזרה שונה)",
      "mc.oneWay": "כיוון אחד",
      "mc.returnCity": "עיר חזרה",
      "mc.city": "עיר",
      "mc.from": "מ-",
      "mc.to": "עד",
      "mc.addStay": "הוספת שהות בעיר",
      "mc.check": "בדיקת תוכנית",
      "mc.save": "שמירת התוכנית בטיול",
      "mc.feasible": "תוכנית אפשרית",
      "mc.notFeasible": "עדיין לא אפשרי",
      "mc.season": "עונתיות",
      "mc.crowds": "עומס מבקרים",
      "mc.carbon": "טביעת פחמן",
      "mc.remove": "הסרה",
      "handoff.title": "הזמנה אצל הספק",
      "handoff.sub": "פתחו את אתר הספק כדי לבדוק מחירים ולהזמין. TripWise אינו אוסף פרטי כרטיס; הלחיצות נשמרות ביומן מקומי במכשיר זה.",
      "handoff.cta": "הזמנה אצל הספק ↗",
      "quotes.title": "מחירים חיים",
      "quotes.refresh": "רענון מחירים חיים",
      "settings.tripGroup": "קבוצת הטיול",
      "settings.affiliate": "תגיות שותף להזמנות",
      "settings.units": "יחידות מרחק",
    },
    zh: {
      "brand.sub": "AI 旅行规划师",
      "header.myTrips": "我的旅行",
      "header.settings": "设置",
      "header.myTripsTitle": "我保存的旅行",
      "header.settingsTitle": "规划设置",
      "events.title": "智能体活动",
      "settings.title": "设置",
      "settings.language.title": "语言",
      "settings.language.note": "界面会立即切换。部分行程详情和 AI 回答可能仍为英文。",
      "settings.language.preview": "日期、数字和货币格式预览",
      "settings.account": "账户",
      "settings.notifications": "通知",
      "settings.data": "数据与隐私",
      "phase.profile": "出行人", "phase.budget": "预算", "phase.preferences": "偏好",
      "phase.destinations": "目的地", "phase.flights": "航班", "phase.accommodation": "酒店",
      "phase.carrental": "租车", "phase.attractions": "景点", "phase.itinerary": "行程",
      "phase.summary": "你的旅行",
      "profile.eyebrow": "第 1 步 · 出行人",
      "profile.title": "谁在旅行？",
      "profile.desc": "告诉我们同行人员，以便量身规划行程。",
      "profile.adults": "成人数",
      "profile.children": "儿童数",
      "profile.childAges": "儿童年龄（用逗号分隔）",
      "profile.origin": "出发城市",
      "profile.originPh": "例如：巴黎、纽约",
      "profile.specialNeeds": "特殊需求",
      "profile.specialNeedsPh": "例如：无障碍通道、素食",
      "profile.continue": "继续 →",
      "profile.preview": "预览一条完整行程",
      "profile.hint": "只想先看看？点击「预览一条完整行程」会立即打开完整的 5 天巴塞罗那与布拉瓦海岸示例行程，无需设置。",
      "summary.overview": "概览",
      "summary.manage": "管理旅行",
      "summary.manageTitle": "管理你的旅行",
      "summary.manageSub": "更改计划、检查问题、核对预订并管理每日行程。概览保持简洁。",
      "summary.backOverview": "返回概览",
      "feedback.button": "发送反馈",
      "feedback.title": "行程反馈",
      "feedback.prompt": "这条行程或这个部分有多大帮助？",
      "feedback.useful": "有用",
      "feedback.not_useful": "没用",
      "feedback.commentPh": "哪些地方好，哪些可以改进？（可选）",
      "feedback.send": "发送反馈",
      "feedback.thanks": "谢谢！反馈只保存在此设备上。",
      "feedback.note": "反馈仅保存在本设备，不会发送到任何地方。",
      "a11y.skip": "跳到主要内容",
      "budget.eyebrow": "第 2 步 · 预算",
      "budget.title": "你的预算多少？",
      "budget.desc": "我们会根据你的日期和花费范围优化计划。",
      "budget.total": "总预算",
      "budget.currency": "货币",
      "budget.checkin": "入住",
      "budget.checkout": "退房",
      "budget.flex": "日期灵活度",
      "budget.fxNote": "其他货币的供应商价格会按离线参考汇率换算成旅行货币（非实时汇率）。",
      "budget.back": "返回",
      "budget.continue": "继续 →",
      "prefs.eyebrow": "第 3 步 · 偏好",
      "prefs.title": "什么让你心动？",
      "prefs.desc": "选择你的兴趣和旅行风格。",
      "prefs.interests": "兴趣（可多选）",
      "prefs.style": "旅行风格",
      "prefs.priority": "首要优先项",
      "prefs.back": "返回",
      "prefs.discover": "发现目的地",
      "prefs.showSample": "查看示例行程",
      "help.title": "帮助中心",
      "help.button": "帮助",
      "tools.title": "旅行工具",
      "tools.sub": "离线携带行程、添加到日历、记录花费并管理偏好。",
      "tools.offlinePack": "下载离线包",
      "tools.addCalendar": "添加到日历 (.ics)",
      "tools.calendarSync": "日历同步",
      "tools.spend": "消费记录",
      "tools.memory": "为你 — 旅行记忆",
      "tools.saveMemory": "保存回忆",
      "tools.optimize": "优化计划",
      "tools.multicity": "多城市计划",
      "today.cardTitle": "今日与行程监控",
      "today.cardSub": "当日视图、行程调整（下雨、延误、少走路）与提醒，支持预览时间控制。",
      "today.open": "打开今日",
      "today.modalTitle": "今日与行程监控",
      "today.somethingChanged": "有变化吗？",
      "today.rain": "下雨",
      "today.flightDelay": "航班延误",
      "today.skipWalking": "少走路",
      "today.cutCost": "减少今日花费",
      "today.applyDay": "应用当日调整",
      "today.discard": "放弃",
      "today.undo": "撤销",
      "today.gettingAround": "今日出行",
      "today.estimatesOnly": "仅为估算 — 非实时路况或时刻表",
      "today.estimate": "估算",
      "today.live": "实时",
      "today.transitNoteTitle": "今日交通备注",
      "today.saveNote": "保存交通备注",
      "today.flightStatusTitle": "航班状态",
      "today.saveFlightStatus": "保存航班状态",
      "today.flightDelayReplan": "重新规划当天",
      "optimizer.heading": "优化计划",
      "optimizer.intro": "预览当天更顺的停留顺序（保持原有时间窗口），或移除非必需的付费景点以符合预算。点击应用前不会更改任何内容。",
      "optimizer.dayLabel": "检查路线的日期",
      "optimizer.checkRoute": "检查路线顺序",
      "optimizer.checkBudget": "检查预算削减",
      "optimizer.apply": "应用更改",
      "mc.heading": "多城市计划",
      "mc.intro": "规划多城市、开口程或单程旅行。TripWise 会检查日期和城市顺序，并显示交通段以及季节、人流和碳足迹的粗略估算。",
      "mc.origin": "出发城市",
      "mc.tripType": "旅行类型",
      "mc.round": "往返",
      "mc.openJaw": "开口程（不同返程城市）",
      "mc.oneWay": "单程",
      "mc.returnCity": "返程城市",
      "mc.city": "城市",
      "mc.from": "从",
      "mc.to": "到",
      "mc.addStay": "添加城市",
      "mc.check": "检查计划",
      "mc.save": "保存到旅行",
      "mc.feasible": "计划可行",
      "mc.notFeasible": "暂不可行",
      "mc.season": "季节",
      "mc.crowds": "人流",
      "mc.carbon": "碳足迹",
      "mc.remove": "移除",
      "handoff.title": "向供应商预订",
      "handoff.sub": "打开供应商网站查看价格并预订。TripWise 不收集银行卡信息；点击会记录在本设备的本地日志中。",
      "handoff.cta": "向供应商预订 ↗",
      "quotes.title": "实时价格",
      "quotes.refresh": "刷新实时价格",
      "settings.tripGroup": "旅行小组",
      "settings.affiliate": "预订合作伙伴标签",
      "settings.units": "距离单位",
    },
  };

  function getLocale() {
    let loc = "";
    try { loc = localStorage.getItem(LOCALE_KEY) || ""; } catch (_) {}
    if (!LOCALES[loc]) loc = (typeof S !== "undefined" && S && LOCALES[S.locale]) ? S.locale : "en";
    return loc;
  }

  function i18nT(key, fallback) {
    const loc = getLocale();
    const cat = CATALOG[loc] || {};
    if (Object.prototype.hasOwnProperty.call(cat, key)) return cat[key];
    return fallback != null ? fallback : key;
  }

  function applyStaticI18n() {
    const loc = getLocale();
    const meta = LOCALES[loc] || LOCALES.en;
    if (typeof document !== "undefined" && document.documentElement) {
      document.documentElement.lang = loc;
      document.documentElement.dir = meta.dir;
      document.documentElement.classList.toggle("rtl", meta.dir === "rtl");
    }
    if (typeof document === "undefined") return;
    document.querySelectorAll("[data-i18n]").forEach(el => {
      const key = el.getAttribute("data-i18n");
      const fallback = el.getAttribute("data-i18n-default") || el.textContent;
      if (!el.hasAttribute("data-i18n-default")) el.setAttribute("data-i18n-default", fallback);
      el.textContent = i18nT(key, fallback);
    });
    document.querySelectorAll("[data-i18n-title]").forEach(el => {
      const key = el.getAttribute("data-i18n-title");
      const fallback = el.getAttribute("data-i18n-title-default") || el.getAttribute("title") || "";
      if (!el.hasAttribute("data-i18n-title-default")) el.setAttribute("data-i18n-title-default", fallback);
      el.setAttribute("title", i18nT(key, fallback));
    });
  }

  function setLocale(loc) {
    if (!LOCALES[loc]) loc = "en";
    try { localStorage.setItem(LOCALE_KEY, loc); } catch (_) {}
    if (typeof S !== "undefined" && S) S.locale = loc;
    applyStaticI18n();
    try{
      let live=document.getElementById('srLive');
      if(!live && document.body){ live=document.createElement('div'); live.id='srLive'; live.className='sr-only'; live.setAttribute('aria-live','polite'); document.body.appendChild(live); }
      if(live) live.textContent='Language: ' + ((LOCALES[loc]||LOCALES.en).label);
    }catch(_){}
    if (typeof renderSettingsModal === "function") {
      const modal = document.getElementById("settingsModal");
      if (modal && modal.style.display !== "none") renderSettingsModal();
    }
    if (typeof render === "function" && typeof S !== "undefined" && S && Number.isFinite(Number(S.phase))) {
      try { render(); } catch (_) {}
    }
  }

  function _intlLocale() { return (LOCALES[getLocale()] || LOCALES.en).intl; }

  function formatLocaleDate(value, options) {
    const d = value instanceof Date ? value : new Date(value);
    if (isNaN(d.getTime())) return String(value == null ? "" : value);
    try { return new Intl.DateTimeFormat(_intlLocale(), options || { year: "numeric", month: "long", day: "numeric" }).format(d); }
    catch (_) { return d.toDateString(); }
  }

  function formatLocaleNumber(value, options) {
    const n = Number(value);
    if (!Number.isFinite(n)) return String(value == null ? "" : value);
    try { return new Intl.NumberFormat(_intlLocale(), options || {}).format(n); }
    catch (_) { return String(n); }
  }

  function formatLocaleCurrency(value, currency) {
    const n = Number(value);
    if (!Number.isFinite(n)) return String(value == null ? "" : value);
    try { return new Intl.NumberFormat(_intlLocale(), { style: "currency", currency: currency || "USD", maximumFractionDigits: 0 }).format(n); }
    catch (_) { return String(n); }
  }

  function localeOptionsHtml(selected) {
    return Object.keys(LOCALES).map(code => `<option value="${code}" ${code === selected ? "selected" : ""}>${LOCALES[code].label}</option>`).join("");
  }

  if (typeof S !== "undefined" && S) S.locale = getLocale();
  window.I18N_LOCALES = LOCALES;
  window.getLocale = getLocale;
  window.i18nT = i18nT;
  window.t = i18nT;
  window.applyStaticI18n = applyStaticI18n;
  window.setLocale = setLocale;
  window.formatLocaleDate = formatLocaleDate;
  window.formatLocaleNumber = formatLocaleNumber;
  window.formatLocaleCurrency = formatLocaleCurrency;
  window.localeOptionsHtml = localeOptionsHtml;
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", applyStaticI18n);
    else applyStaticI18n();
  }
})();
