/* Before you go — translated general checklist + curated destination-specific official links. */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  const TXT = {
    en: { title: "Before you go", intro: "General checklist — always confirm with official government, airline and hotel sources before you travel.",
      passport: "Passport & visa:", passportTxt: "check expiry, blank pages and entry rules for your nationality —",
      advisory: "Travel advisories:", advisoryTxt: "check your government's current advice —",
      health: "Health:", healthTxt: "check official health and vaccination guidance —",
      insurance: "Insurance & emergency:", insuranceTxt: "save your policy number and local embassy contact; in the EU/UK call",
      emergency112: "112", emergencyEnd: "in an emergency.",
      loading: "Loading destination-specific official sources…", sourcesFor: "Official sources for", checked: "links checked",
      emergency: "Emergency", offline: "Destination-specific sources are unavailable offline — use the general official links above." },
    ru: { title: "Перед поездкой", intro: "Общий чек-лист — всегда проверяйте информацию на официальных сайтах государственных органов, авиакомпании и отеля перед поездкой.",
      passport: "Паспорт и виза:", passportTxt: "проверьте срок действия, пустые страницы и правила въезда для вашего гражданства —",
      advisory: "Предупреждения о поездках:", advisoryTxt: "проверьте актуальные рекомендации вашего правительства —",
      health: "Здоровье:", healthTxt: "проверьте официальные рекомендации по здоровью и прививкам —",
      insurance: "Страховка и экстренные случаи:", insuranceTxt: "сохраните номер полиса и контакты посольства; в ЕС/Великобритании звоните",
      emergency112: "112", emergencyEnd: "в экстренной ситуации.",
      loading: "Загружаем официальные источники для направления…", sourcesFor: "Официальные источники:", checked: "ссылки проверены",
      emergency: "Экстренный номер", offline: "Официальные источники для направления недоступны офлайн — используйте общие официальные ссылки выше." },
    he: { title: "לפני שיוצאים לדרך", intro: "רשימת בדיקה כללית — תמיד יש לאמת מול מקורות רשמיים של הממשלה, חברת התעופה והמלון לפני הנסיעה.",
      passport: "דרכון וויזה:", passportTxt: "בדקו תוקף, עמודים ריקים וכללי כניסה לפי האזרחות שלכם —",
      advisory: "אזהרות נסיעה:", advisoryTxt: "בדקו את ההמלצות המעודכנות של הממשלה שלכם —",
      health: "בריאות:", healthTxt: "בדקו הנחיות רשמיות לבריאות וחיסונים —",
      insurance: "ביטוח ומקרי חירום:", insuranceTxt: "שמרו את מספר הפוליסה ופרטי השגרירות; באיחוד האירופי/בריטניה חייגו",
      emergency112: "112", emergencyEnd: "במקרה חירום.",
      loading: "טוען מקורות רשמיים ליעד…", sourcesFor: "מקורות רשמיים עבור", checked: "הקישורים נבדקו",
      emergency: "חירום", offline: "מקורות רשמיים ליעד אינם זמינים באופליין — השתמשו בקישורים הרשמיים הכלליים למעלה." },
    zh: { title: "出行前", intro: "通用清单——出行前请务必在政府、航空公司和酒店官方渠道确认信息。",
      passport: "护照与签证：", passportTxt: "检查有效期、空白页和国籍对应的入境规则——",
      advisory: "旅行提醒：", advisoryTxt: "查看你所在政府的最新建议——",
      health: "健康：", healthTxt: "查看官方健康与疫苗建议——",
      insurance: "保险与紧急情况：", insuranceTxt: "保存保单号和当地使领馆联系方式；在欧盟/英国请拨打",
      emergency112: "112", emergencyEnd: "寻求紧急帮助。",
      loading: "正在加载目的地官方来源…", sourcesFor: "官方来源：", checked: "链接检查日期",
      emergency: "紧急电话", offline: "离线时无法获取目的地专属来源——请使用上方的通用官方链接。" }
  };
  function _locale() { return typeof getLocale === "function" ? getLocale() : "en"; }
  function renderBeforeYouGoCard() {
    const T = TXT[_locale()] || TXT.en;
    const sel = window.TripStore ? TripStore.getSelections() : { destination: S.selectedDest };
    const res = window.TripStore ? TripStore.getResults() : { destinations: S.destinations };
    const dest = res.destinations[sel.destination];
    const place = dest && dest.name ? dest.name : "";
    const title = (S.itinerary && S.itinerary.title) || "";
    setTimeout(() => {
      if (typeof loadDestinationOfficialInfo === "function") loadDestinationOfficialInfo(place || title);
    }, 0);
    const mobile = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(max-width: 820px)").matches;
    return `<details class="card info-card before-you-go" data-testid="before-you-go"${mobile ? "" : " open"}>
      <summary class="info-card-head byg-summary"><span class="info-card-title">${icon("info")} ${_esc(T.title)}${place ? ` — ${_esc(place)}` : ""}</span><span class="byg-chevron" aria-hidden="true">${icon("chevron")}</span></summary>
      <div class="byg-body">
      <div class="muted byg-intro">${_esc(T.intro)}</div>
      <div class="byg-cols">
        <ul class="byg-list">
          <li><strong>${_esc(T.passport)}</strong> ${_esc(T.passportTxt)} <a href="https://www.iatatravelcentre.com/" target="_blank" rel="noopener noreferrer">IATA Travel Centre</a>.</li>
          <li><strong>${_esc(T.advisory)}</strong> ${_esc(T.advisoryTxt)} <a href="https://www.gov.uk/foreign-travel-advice" target="_blank" rel="noopener noreferrer">UK Foreign travel advice</a>.</li>
          <li><strong>${_esc(T.health)}</strong> ${_esc(T.healthTxt)} <a href="https://wwwnc.cdc.gov/travel" target="_blank" rel="noopener noreferrer">CDC Travelers' Health</a>.</li>
          <li><strong>${_esc(T.insurance)}</strong> ${_esc(T.insuranceTxt)} <strong>${_esc(T.emergency112)}</strong> ${_esc(T.emergencyEnd)}</li>
        </ul>
        <div id="bygCountryInfo" data-testid="byg-country-info" class="byg-country-info"><div class="muted" style="font-size:12px">${_esc(T.loading)}</div></div>
      </div>
      </div>
    </details>`;
  }
  async function loadDestinationOfficialInfo(destination) {
    const el = document.getElementById("bygCountryInfo");
    if (!el) return;
    const T = TXT[_locale()] || TXT.en;
    try {
      const q = encodeURIComponent(String(destination || ""));
      const res = await fetch(`/api/travel-info?destination=${q}`);
      if (!res.ok) throw new Error("unavailable");
      const data = await res.json();
      const p = data && data.profile;
      if (!p) {
        el.innerHTML = `<div class="muted" style="font-size:12px;line-height:1.5">${_esc((data && data.note) || T.offline)}</div>`;
        return;
      }
      const countryLabel = typeof uiText === "function" ? uiText(p.country) : p.country;
      const linkLabels = (p.links || []).map(l => `<li><a href="${_esc(l.url)}" target="_blank" rel="noopener noreferrer">${_esc(typeof uiText === "function" ? uiText(l.label) : l.label)}</a></li>`).join("");
      el.innerHTML = `<div style="font-size:12.5px"><strong>${_esc(T.sourcesFor)} ${_esc(countryLabel)}</strong> <span class="muted" style="font-size:12px">${_esc(T.checked)} ${_esc(p.checkedAt)}</span></div>
        <ul style="margin:4px 0 4px;padding-left:18px;font-size:12.5px;line-height:1.55">${linkLabels}</ul>
        <div class="muted" style="font-size:12px;line-height:1.5">${_esc(T.emergency)}: <strong>${_esc(p.emergency)}</strong> · ${_esc(p.embassyHint)}</div>
        <div class="muted" style="font-size:12px;line-height:1.45;margin-top:3px">${_esc(typeof uiText === "function" ? uiText(p.note) : p.note)}</div>
        ${p.reviewDue ? `<div class="review-warning" data-testid="byg-review-due" style="font-size:12px;margin-top:4px">${_esc(p.reviewNote || "")}</div>` : ""}`;
    } catch (_) {
      el.innerHTML = `<div class="muted" style="font-size:12px;line-height:1.5">${_esc(T.offline)}</div>`;
    }
  }
  window.renderBeforeYouGoCard = renderBeforeYouGoCard;
  window.loadDestinationOfficialInfo = loadDestinationOfficialInfo;
})();
