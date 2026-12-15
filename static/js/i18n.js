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
