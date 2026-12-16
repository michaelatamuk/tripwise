/* P5-6 Help center — field guide (follows the app language; no separate language state) */
(function () {
  const CATS = {
    plan: { en: 'Plan a trip', ru: 'Планирование', he: 'תכנון טיול', zh: '规划旅行' },
    during: { en: 'During the trip', ru: 'В поездке', he: 'במהלך הטיול', zh: '旅途中' },
    tools: { en: 'Trips & tools', ru: 'Поездка и инструменты', he: 'טיולים וכלים', zh: '旅行与工具' },
    privacy: { en: 'Privacy & data', ru: 'Приватность и данные', he: 'פרטיות ונתונים', zh: '隐私与数据' },
    faq: { en: 'FAQ', ru: 'Частые вопросы', he: 'שאלות נפוצות', zh: '常见问题' }
  };
  const CHROME = {
    en: { title:'Help center', search:'Search help', home:'Start here', homeTitle:'How can we help?', homeSub:'Short, practical guides for planning a trip, using it on the road and keeping your data yours.', back:'Back to all help topics', tiles:[
      ['plan','Plan your first trip','Pick a mode, answer three quick steps and get a full trip.'],
      ['during','Use Today while traveling','See what is now and next, handle disruptions and re-plan the day.'],
      ['tools','Find the right tool','View trip, Work on trip and where every tool lives.'],
      ['privacy','Your data & privacy','What stays on this machine and how to back it up.']
    ], popular:'Popular questions', footerLang:'Interface language', change:'Change in Settings', feedback:'Feedback', noResults:'No guides match your search.', results:'Guides found', related:'Open guide' },
    ru: { title:'Справка', search:'Поиск по справке', home:'Начало', homeTitle:'Чем помочь?', homeSub:'Короткие практические инструкции: как спланировать поездку, пользоваться ей в дороге и сохранить свои данные.', back:'Ко всем темам справки', tiles:[
      ['plan','Спланировать первую поездку','Выберите режим, пройдите три шага и получите готовый план.'],
      ['during','«Сегодня» в дороге','Что сейчас и дальше, как справиться с изменениями и перестроить день.'],
      ['tools','Найти нужный инструмент','«Смотреть поездку», «Заниматься поездкой» и где что находится.'],
      ['privacy','Данные и приватность','Что хранится на этом устройстве и как сделать резервную копию.']
    ], popular:'Частые вопросы', footerLang:'Язык интерфейса', change:'Изменить в настройках', feedback:'Отзыв', noResults:'Ничего не найдено.', results:'Найдено материалов', related:'Открыть руководство' },
    he: { title:'מרכז עזרה', search:'חיפוש בעזרה', home:'התחלה', homeTitle:'איך נוכל לעזור?', homeSub:'מדריכים קצרים ומעשיים: לתכנן טיול, להשתמש בו בדרך ולשמור על הנתונים שלכם.', back:'לכל נושאי העזרה', tiles:[
      ['plan','לתכנן את הטיול הראשון','בחרו מצב, ענו על שלושה שלבים וקבלו טיול מלא.'],
      ['during','שימוש ב«היום» בדרך','מה קורה עכשיו והבא בתור, איך מתמודדים עם שינויים ומתכננים מחדש את היום.'],
      ['tools','למצוא את הכלי הנכון','צפייה בטיול, טיפול בטיול ואיפה כל כלי נמצא.'],
      ['privacy','נתונים ופרטיות','מה נשמר במכשיר הזה ואיך ליצור גיבוי.']
    ], popular:'שאלות נפוצות', footerLang:'שפת הממשק', change:'שינוי בהגדרות', feedback:'משוב', noResults:'לא נמצאו מדריכים.', results:'מדריכים נמצאו', related:'פתיחת מדריך' },
    zh: { title:'帮助中心', search:'搜索帮助', home:'开始', homeTitle:'需要什么帮助？', homeSub:'简短实用的指南：如何规划旅行、在旅途中使用，以及保护你的数据。', back:'返回全部帮助主题', tiles:[
      ['plan','规划第一次旅行','选择模式，完成三个简单步骤，获得完整行程。'],
      ['during','旅途中使用“今日”','查看现在和下一站，处理变化并重新安排当天。'],
      ['tools','找到合适的工具','“查看行程”“打理行程”以及各工具的位置。'],
      ['privacy','数据与隐私','哪些数据保存在本设备上，以及如何备份。']
    ], popular:'常见问题', footerLang:'界面语言', change:'在设置中更改', feedback:'反馈', noResults:'没有找到匹配的指南。', results:'找到指南', related:'打开指南' }
  };
  const ARTICLES = [
    { id:'plan', cat:'plan', title:{en:'Plan your first trip',ru:'Спланировать первую поездку',he:'לתכנן את הטיול הראשון',zh:'规划第一次旅行'},
      lead:{en:'You can plan a whole trip without an account — or open a finished example first.',ru:'Поездку можно спланировать без аккаунта — или сначала открыть готовый пример.',he:'אפשר לתכנן טיול שלם בלי חשבון — או לפתוח קודם דוגמה מוכנה.',zh:'无需账户即可规划完整旅行，也可以先打开一个完成的示例。'},
      steps:[
        {h:{en:'Choose how TripWise plans',ru:'Выберите режим планирования',he:'בחרו איך TripWise מתכננת',zh:'选择 TripWise 的规划方式'},path:['Settings','Planning mode'],p:{en:'Deep Planning is the most thorough and needs a local JiuwenSwarm gateway. Quick Planning is fast and needs a model API key. Instant Preview opens a fixed Paris → Barcelona sample with no key or server.',ru:'Deep Planning — самый подробный, нужен локальный шлюз JiuwenSwarm. Quick Planning — быстрый, нужен ключ API модели. Instant Preview открывает готовый пример Париж → Барселона без ключа и сервера.',he:'Deep Planning הוא היסודי ביותר ודורש שער JiuwenSwarm מקומי. Quick Planning מהיר ודורש מפתח API למודל. Instant Preview פותח דוגמה קבועה פריז → ברצלונה ללא מפתח או שרת.',zh:'Deep Planning 最全面，需要本地 JiuwenSwarm 网关。Quick Planning 快速，需要模型 API 密钥。Instant Preview 打开固定的巴黎 → 巴塞罗那示例，无需密钥或服务器。'}},
        {h:{en:'Fill in Trip details',ru:'Заполните «О поездке»',he:'מלאו את פרטי הטיול',zh:'填写旅行概要'},path:['Trip details'],p:{en:'Who is traveling, dates and budget, then preferences. Choose Next in the bottom bar after each step.',ru:'Кто едет, даты и бюджет, затем предпочтения. После каждого шага нажимайте «Далее» в нижней панели.',he:'מי נוסע, תאריכים ותקציב, ואז העדפות. לחצו על הבא בסרגל התחתון אחרי כל שלב.',zh:'填写出行人、日期和预算，然后填写偏好。每一步后在底部栏点击“下一步”。'}},
        {h:{en:'Choose options and get the trip',ru:'Выберите варианты и получите поездку',he:'בחרו אפשרויות וקבלו את הטיול',zh:'挑选方案并获得行程'},path:['Choose options'],p:{en:'Pick a destination, flights, hotel, car and attractions — or skip any section. Then generate the itinerary and open Your trip. Or open My Trips → Open sample to explore a finished Barcelona & Costa Brava trip.',ru:'Выберите направление, рейсы, отель, авто и достопримечательности — или пропустите раздел. Затем составьте маршрут и откройте «Вашу поездку». Либо откройте «Мои поездки» → «Открыть пример» — готовую поездку Барселона и Коста-Брава.',he:'בחרו יעד, טיסות, מלון, רכב ואטרקציות — או דלגו על מדור. לאחר מכן צרו מסלול ופתחו את הטיול שלכם. או פתחו את הטיולים שלי → פתח דוגמה.',zh:'选择目的地、航班、酒店、租车和景点，或跳过某部分。然后生成行程并打开“您的旅行”。也可以在“我的旅行”中加载 5 日示例。'}}
      ],
      note:{en:'Planning prices are estimates, not live quotes. Book with provider opens the provider site so you can check the real price.',ru:'Цены при планировании — оценки, а не живые котировки. «Забронировать у провайдера» открывает сайт провайдера, где можно проверить реальную цену.',he:'מחירי התכנון הם הערכות, לא הצעות חיות. כפתור ההזמנה פותח את אתר הספק כדי לבדוק את המחיר האמיתי.',zh:'规划中的价格是估算值，不是实时报价。“向供应商预订”会打开供应商网站以查看真实价格。'} },
    { id:'during', cat:'during', title:{en:'Use Today while traveling',ru:'«Сегодня» в дороге',he:'שימוש ב«היום» בדרך',zh:'旅途中使用“今日”'},
      lead:{en:'Today turns the plan into a day view you can act on.',ru:'«Сегодня» превращает план в обзор дня, по которому можно действовать.',he:'«היום» הופך את התוכנית לתצוגה יומית שאפשר לפעול לפיה.',zh:'“今日”把计划变成可操作的当天视图。'},
      steps:[
        {h:{en:'Open the day',ru:'Откройте день',he:'פתחו את היום',zh:'打开当天'},path:['Work on trip','On the day','Today & alerts'],p:{en:'Pick a day or use the preview time to see what is happening Now and Next.',ru:'Выберите день или используйте время предпросмотра, чтобы увидеть «Сейчас» и «Далее».',he:'בחרו יום או השתמשו בזמן התצוגה המקדימה כדי לראות מה קורה עכשיו והבא בתור.',zh:'选择日期或使用预览时间查看“现在”和“下一站”。'}},
        {h:{en:'Read estimates honestly',ru:'Отличайте оценку от живых данных',he:'הבדילו בין הערכה למידע חי',zh:'区分估算与实时信息'},p:{en:'Travel legs marked Estimate use straight-line distance from saved coordinates. Live appears only when a live route source is connected. Flight status is your own note, not a live airline feed.',ru:'Переезды с меткой «Оценка» используют расстояние по прямой от сохранённых координат. «Онлайн» появляется только при подключённом источнике маршрутов. Статус рейса — ваша заметка, а не данные авиакомпании в реальном времени.',he:'מקטעי נסיעה המסומנים כ«הערכה» משתמשים בקו אווירי מהקואורדינטות השמורות. «חי» מופיע רק כשמחובר מקור מסלולים חי. סטטוס הטיסה הוא ההערה שלכם, לא עדכון חי של חברת התעופה.',zh:'标为“估算”的出行路段使用已保存坐标的直线距离。“实时”仅在连接实时路线数据源时出现。航班状态是你自己的备注，不是航空公司实时数据。'}},
        {h:{en:'Handle a change',ru:'Справьтесь с изменением',he:'התמודדו עם שינוי',zh:'处理变化'},p:{en:'Choose Rain, Flight delay, Skip walking or Cut today\'s cost, review the preview, then Apply day change or Discard. Undo restores the day after applying.',ru:'Выберите «Дождь», «Задержка рейса», «Меньше ходьбы» или «Сократить расходы дня», проверьте предпросмотр, затем «Применить изменение дня» или «Отменить». После применения можно нажать «Отменить».',he:'בחרו גשם, עיכוב טיסה, פחות הליכה או צמצום עלויות היום, בדקו את התצוגה המקדימה ואז החל שינוי יום או בטל. לאחר ההחלה אפשר לבטל.',zh:'选择下雨、航班延误、少走路或减少当天花费，查看预览后点击“应用当日调整”或“放弃”。应用后可撤销。'}}
      ],
      note:{en:'Trip Watch logs alerts in the app. Email, phone webhook and browser push are set up in Settings → Notifications.',ru:'Trip Watch записывает оповещения в приложении. Email, вебхук и push настраиваются в «Настройки» → «Уведомления».',he:'Trip Watch רושם התראות באפליקציה. אימייל, וובהוק טלפון ו-push מוגדרים בהגדרות → התראות.',zh:'Trip Watch 会在应用内记录提醒。邮件、电话 webhook 和浏览器推送可在“设置”→“通知”中配置。'} },
    { id:'tools', cat:'tools', title:{en:'Find the right tool',ru:'Найти нужный инструмент',he:'למצוא את הכלי הנכון',zh:'找到合适的工具'},
      lead:{en:'Once a trip exists, the trip bar switches between two places: View trip and Work on trip.',ru:'Когда поездка готова, в шапке поездки появляется переключатель между «Смотреть поездку» и «Заниматься поездкой».',he:'כשהטיול קיים, סרגל הטיול מחליף בין שני מקומות: צפייה בטיול וטיפול בטיול.',zh:'行程创建后，行程栏可在“查看行程”和“打理行程”之间切换。'},
      steps:[
        {h:{en:'View trip is for reading',ru:'«Смотреть поездку» — для просмотра',he:'צפייה בטיול היא לקריאה',zh:'“查看行程”用于浏览'},p:{en:'Map, daily itinerary, budget, good-to-know cards, bookings, packing list, sharing and print/PDF.',ru:'Карта, маршрут по дням, бюджет, полезные карточки, брони, список вещей, шаринг и печать/PDF.',he:'מפה, מסלול יומי, תקציב, כרטיסי מידע, הזמנות, רשימת אריזה, שיתוף והדפסה/PDF.',zh:'地图、每日行程、预算、实用信息、预订、打包清单、分享和打印/PDF。'}},
        {h:{en:'Work on trip groups the tools',ru:'«Заниматься поездкой» собирает инструменты',he:'טיפול בטיול מרכז את הכלים',zh:'“打理行程”集中工具'},p:{en:'Plan: Change trip, Plan styles, Check trip, Quick vs Deep, Multi-city plan. Book: Bookings & prices. On the day: Today & alerts (with Test a day), Spending, Calendar sync. Change trip previews every edit, includes Optimize plan, and offers alternatives when something is locked; Compare ways to plan runs Quick and Deep live for this trip without changing it.',ru:'Планирование: «Изменить поездку», «Стили поездки», «Проверить поездку», Quick или Deep, «Мульти-город». Бронирование: «Брони и цены». В день поездки: «Сегодня и оповещения» (с «Проверить день»), «Расходы», «Синхронизация календаря». «Изменить поездку» показывает предпросмотр каждой правки, включает «Оптимизировать план» и предлагает варианты, если что-то заблокировано; «Сравнить способы планирования» запускает Quick и Deep вживую для этой поездки, не меняя её.',he:'תכנון: שינוי הטיול, בדיקת הטיול, השוואת דרכי תכנון, תוכנית רב-עירונית. הזמנות: הזמנות ומחירים. ביום הנסיעה: היום והתראות, הוצאות, אופליין ויומן. הבנת הטיול: עובדות ותרחישים. שינוי הטיול מציג תצוגה מקדימה לכל שינוי, כולל אופטימיזציית תוכנית, ומציע חלופות כשמשהו נעול; השוואת דרכי תכנון מריצה Quick ו-Deep חיים על הטיול בלי לשנות אותו.',zh:'规划：更改行程、检查行程、比较规划方式、多城市计划。预订：预订与价格。出行当天：今日与提醒、花费、离线与日历。了解行程：事实与情景。“更改行程”会预览每次修改，包含“优化计划”，并在内容被锁定时提供备选方案；“比较规划方式”会为本次旅行实时运行 Quick 和 Deep，不会修改行程。'}},
        {h:{en:'Where the other tools live',ru:'Где находятся остальные инструменты',he:'איפה נמצאים שאר הכלים',zh:'其他工具在哪里'},p:{en:'View trip → More holds Download offline pack, Add to calendar (.ics) and Trip debrief; Work on trip holds Calendar sync and Spending. Optimize plan lives in Change trip. Travel memory is in Settings → Travel memory; Feedback is the button at the top of Help.',ru:'В «Смотреть поездку» → «Ещё» есть «Скачать офлайн-пакет», «В календарь (.ics)» и «Итоги поездки»; в «Заниматься поездкой» — «Синхронизация календаря» и «Расходы». «Оптимизировать план» находится в «Изменить поездку». Память — в «Настройки» → «Память и предпочтения»; отзыв — кнопка вверху справки.',he:'ב«אופליין ויומן» נמצאים הורדת חבילה לא מקוונת, הוספה ליומן (.ics) וסנכרון יומן; «הוצאות» עוקבות אחרי הוצאות אמיתיות. אופטימיזציית תוכנית נמצאת בשינוי הטיול. זיכרון, סיכום הטיול ומשוב נמצאים בהגדרות → פרטיות ונתונים.',zh:'“离线与日历”包含下载离线包、添加到日历（.ics）和日历同步；“花费”用于记录真实支出。“优化计划”位于“更改行程”。记忆、行程总结和反馈位于“设置”→“隐私与数据”。'}},
        {h:{en:'Assistant panel',ru:'Панель помощника',he:'פאנל העוזר',zh:'助手面板'},p:{en:'When the assistant is enabled, the Assistant button in the trip bar opens Proposals, Missions, Preferences and Activity. Proposals are verified and never auto-apply; use explicit Apply, Dismiss or Undo. Missions are grouped so duplicate quick checks do not pile up; pause, remove or tidy extra copies. Quick actions include Watch weather, Day briefing, Check booking and Check calendar.',ru:'Когда помощник включён, кнопка «Помощник» в панели поездки открывает Предложения, Задачи, Настройки и Активность. Предложения проверены и никогда не применяются автоматически — используйте явные «Применить», «Скрыть» или «Отменить». Задачи сгруппированы, чтобы одинаковые быстрые проверки не копились; их можно ставить на паузу, удалять и убирать лишние копии. Быстрые действия: «Наблюдать за погодой», «Брифинг на день», «Проверить бронь» и «Проверить календарь».',he:'כשהעוזר פעיל, כפתור העוזר בסרגל הטיול פותח הצעות, משימות, העדפות ופעילות. הצעות מאומתות ולא מוחלות אוטומטית — השתמשו בהחלה, סגירה או ביטול מפורשים. המשימות מקובצות כדי שבדיקות מהירות לא ייערמו; אפשר להשהות, להסיר ולנקות עותקים מיותרים. פעולות מהירות כוללות מעקב מזג אוויר, תדריך ליום, בדיקת הזמנה ובדיקת יומן.',zh:'启用助手后，行程栏中的“助手”按钮打开建议、任务、偏好设置和动态。建议经过校验且绝不会自动应用——请使用显式的应用、忽略或撤销。任务会自动分组，避免重复的快捷检查堆积；可以暂停、移除和清理多余副本。快捷操作包括观察天气、每日简报、检查预订和检查日历。'}}
      ] },
    { id:'offline', cat:'during', title:{en:'Take it offline',ru:'Взять с собой офлайн',he:'לקחת אופליין',zh:'离线携带'},
      lead:{en:'Download one file before you lose signal.',ru:'Скачайте один файл до того, как пропадёт связь.',he:'הורידו קובץ אחד לפני שאין קליטה.',zh:'在失去信号前下载一个文件。'},
      steps:[
        {h:{en:'Download the pack',ru:'Скачайте пакет',he:'הורידו את החבילה',zh:'下载离线包'},path:['View trip','More','Download offline pack'],p:{en:'Save the HTML file on your phone or laptop.',ru:'Сохраните HTML-файл на телефон или ноутбук.',he:'שמרו את קובץ ה-HTML בטלפון או במחשב.',zh:'把 HTML 文件保存在手机或电脑上。'}},
        {h:{en:'Know what needs internet',ru:'Что всё равно требует интернета',he:'מה עדיין דורש אינטרנט',zh:'哪些仍需要网络'},p:{en:'The pack contains your itinerary, confirmations, budget, spend log, phrases, checklist, notes and a schematic route. Maps, weather, photos, live prices and rate refreshes still need a connection.',ru:'В пакете: маршрут, подтверждения, бюджет, журнал расходов, фразы, чек-лист, заметки и схематичный маршрут. Карты, погода, фото, живые цены и обновление курсов по-прежнему требуют интернет.',he:'החבילה כוללת מסלול, אישורים, תקציב, יומן הוצאות, ביטויים, רשימת אריזה, הערות ומסלול סכמטי. מפות, מזג אוויר, תמונות, מחירים חיים ועדכון שערים עדיין דורשים חיבור.',zh:'离线包包含行程、确认单、预算、支出记录、常用语、清单、备注和示意路线。地图、天气、照片、实时价格和汇率更新仍需要网络。'}},
        {h:{en:'Trip wallet & offline queue',ru:'Кошелёк поездки и офлайн-очередь',he:'ארנק טיול ותור לא מקוון',zh:'旅行钱包与离线队列'},p:{en:'The Offline Pack also includes a Trip wallet with brief, confirmed references/addresses, emergency reminder and privacy note (5 MB cap). In Work on trip → On the day → Offline & calendar → Offline queue, transit notes, expense drafts and alert dismissals saved without signal stay on this device and sync when you are back online; external actions are never queued.',ru:'Офлайн-пакет также содержит «Кошелёк поездки»: бриф, подтверждённые референсы/адреса, напоминание об экстренных номерах и примечание о приватности (лимит 5 МБ). В «Заниматься поездкой» → «В день поездки» → «Офлайн и календарь» → «Офлайн-очередь» заметки о транспорте, черновики расходов и скрытые оповещения, сохранённые без сети, остаются на этом устройстве и синхронизируются при подключении; внешние действия никогда не ставятся в очередь.',he:'החבילה הלא מקוונת כוללת גם ארנק טיול עם תדריך, הפניות/כתובות מאושרות, תזכורת חירום והערת פרטיות (עד 5MB). ב«טיפול בטיול → ביום הנסיעה → אופליין ויומן → תור לא מקוון», הערות תחבורה, טיוטות הוצאות והסתרות התראות שנשמרו ללא קליטה נשארות במכשיר ומסונכרנות כשהחיבור חוזר; פעולות חיצוניות לא נכנסות לתור.',zh:'离线包还包含旅行钱包：简报、已确认的参考号/地址、紧急提醒和隐私说明（上限 5 MB）。在打理行程 → 出行当天 → 离线与日历 → 离线队列中，离线保存的交通备注、费用草稿和提醒忽略只保留在本设备，联网后同步；外部操作绝不会进入队列。'}}
      ],
      note:{en:'The Offline Pack is generated in English for now.',ru:'Офлайн-пакет пока формируется на английском.',he:'החבילה הלא מקוונת נוצרת כרגע באנגלית.',zh:'离线包目前以英文生成。'} },
    { id:'privacy', cat:'privacy', title:{en:'Your data & privacy',ru:'Данные и приватность',he:'נתונים ופרטיות',zh:'数据与隐私'},
      lead:{en:'TripWise is local-first: you can plan, save and use the app without an account.',ru:'TripWise устроен локально: планировать, сохранять и пользоваться приложением можно без аккаунта.',he:'TripWise פועלת מקומית: אפשר לתכנן, לשמור ולהשתמש באפליקציה בלי חשבון.',zh:'TripWise 以本地优先：无需账户即可规划、保存和使用。'},
      steps:[
        {h:{en:'Where your data lives',ru:'Где хранятся данные',he:'איפה הנתונים שלכם',zh:'数据保存在哪里'},p:{en:'On your own computer, trips, revisions, documents and memories stay in the local database, with a browser copy in this browser. On a hosted demo, data lives on that server and may be temporary.',ru:'На вашем компьютере поездки, версии, документы и память хранятся в локальной базе и копии в браузере. На размещённом демо данные находятся на сервере и могут быть временными.',he:'במחשב שלכם, טיולים, גרסאות, מסמכים וזיכרונות נשמרים במסד הנתונים המקומי ובעותק בדפדפן. בדמו מתארח הנתונים נמצאים בשרת ועשויים להיות זמניים.',zh:'在你自己的电脑上，旅行、版本、文档和记忆保存在本地数据库（local app storage）及浏览器副本中。在托管演示中，数据位于服务器，可能是临时的。'}},
        {h:{en:'Backup and restore',ru:'Резервная копия и восстановление',he:'גיבוי ושחזור',zh:'备份与恢复'},path:['Settings','Privacy & data'],p:{en:'Download backup saves your trips and related data. Restore backup brings them back. Export current trip saves one trip as JSON. TripWise never collects or stores card details.',ru:'«Скачать резервную копию» сохраняет поездки и связанные данные. «Восстановить копию» возвращает их. «Экспортировать текущую поездку» сохраняет одну поездку в JSON. TripWise никогда не собирает и не хранит данные банковских карт.',he:'הורדת גיבוי שומרת את הטיולים והנתונים הקשורים. שחזור גיבוי מחזיר אותם. ייצוא הטיול הנוכחי שומר טיול אחד כ-JSON. TripWise אינה אוספת או שומרת פרטי כרטיס אשראי.',zh:'下载备份会保存旅行及相关数据。恢复备份可将其还原。导出当前行程会以 JSON 保存单个旅行。TripWise 从不收集或存储银行卡信息。'}},
        {h:{en:'Accounts and sync are optional',ru:'Аккаунт и синхронизация необязательны',he:'חשבון וסנכרון הם אופציונליים',zh:'账户与同步是可选的'},p:{en:'Signing in, trip groups, comments, votes, shared expenses and sync only happen if you choose to use them. Model API keys are stored in local app settings and masked when shown again.',ru:'Вход, группы, комментарии, голосования, общие расходы и синхронизация работают только если вы их включите. Ключи API хранятся в локальных настройках и скрываются при повторном показе.',he:'התחברות, קבוצות טיול, תגובות, הצבעות, הוצאות משותפות וסנכרון פועלים רק אם תבחרו להשתמש בהם. מפתחות API נשמרים בהגדרות המקומיות ומוסתרים בהצגה חוזרת.',zh:'登录、旅行群组、评论、投票、共享支出和同步仅在你选择使用时才生效。模型 API 密钥保存在本机设置中，再次显示时会隐藏。'}}
      ],
      note:{en:'On the free online demo nothing survives a restart. Do not enter real booking documents, card details or API keys there.',ru:'На бесплатном онлайн-демо ничего не сохраняется после перезапуска. Не вводите там настоящие документы брони, данные карт и ключи API.',he:'בדמו החינמי המקוון שום דבר לא נשמר לאחר הפעלה מחדש. אל תזינו שם מסמכי הזמנה אמיתיים, פרטי כרטיסים או מפתחות API.',zh:'在免费在线演示中，重启后数据不会保留。请勿在那里输入真实预订文档、银行卡信息或 API 密钥。'} },
    { id:'faq', cat:'faq', title:{en:'Quick answers',ru:'Короткие ответы',he:'תשובות מהירות',zh:'快速回答'},
      lead:{en:'Short answers to the questions people ask most.',ru:'Коротко о том, что спрашивают чаще всего.',he:'תשובות קצרות לשאלות הנפוצות.',zh:'常见问题的简短回答。'},
      steps:[
        {h:{en:'Instant Preview vs the 5-day sample?',ru:'Instant Preview или пример на 5 дней?',he:'Instant Preview או דמו 5 ימים?',zh:'Instant Preview 与 5 日示例有何区别？'},p:{en:'Instant Preview is the fixed 2-day Paris → Barcelona sample inside planning. The 5-day sample is the richer Barcelona & Costa Brava trip in My Trips, built for trying Check trip, Bookings & prices and Today & alerts.',ru:'Instant Preview — фиксированный пример на 2 дня Париж → Барселона внутри планирования. Демо на 5 дней — более насыщенная поездка Барселона и Коста-Брава в «Моих поездках» для проверки инструментов.',he:'Instant Preview היא דוגמת 2 הימים הקבועה פריז → ברצלונה בתכנון. דוגמת 5 הימים הוא הטיול העשיר ברצלונה וקוסטה בראווה ב«טיולים שלי», לניסוי כלי העבודה.',zh:'Instant Preview 是规划中的固定 2 日巴黎 → 巴塞罗那示例。5 日示例是“我的旅行”中更丰富的巴塞罗那与布拉瓦海岸行程，用于体验各项工具。'}},
        {h:{en:'Why do some parts stay in English?',ru:'Почему часть текста на английском?',he:'למה חלקים נשארים באנגלית?',zh:'为什么有些内容仍是英文？'},p:{en:'Core screens are translated into English, Русский, עברית and 简体中文. Some generated trip details, AI answers, deep tool text and the Offline Pack may still be in English. Change the interface language in Settings → Language.',ru:'Основные экраны переведены на English, Русский, עברית и 简体中文. Некоторые созданные детали поездки, ответы ИИ, глубокие инструменты и офлайн-пакет могут оставаться на английском. Язык меняется в «Настройки» → «Язык».',he:'המסכים המרכזיים מתורגמים ל-English, Русский, עברית ו-简体中文. חלק מפרטי הטיול, תשובות AI, טקסטים של כלים מתקדמים והחבילה הלא מקוונת עשויים להישאר באנגלית. שפת הממשק משתנה בהגדרות → שפה.',zh:'核心界面已翻译为 English、Русский、עברית 和 简体中文。部分生成的旅行详情、AI 回答、高级工具文本和离线包可能仍为英文。可在“设置”→“语言”中更改。'}},
        {h:{en:'Why will Deep Planning not start?',ru:'Почему Deep Planning не запускается?',he:'למה Deep Planning לא מתחיל?',zh:'为什么 Deep Planning 无法启动？'},p:{en:'It needs a local JiuwenSwarm gateway, which is not included. In Settings → Planning mode choose Quick Planning with a model API key, or Instant Preview. Compare ways to plan shows the real status of both engines for your trip.',ru:'Нужен локальный шлюз JiuwenSwarm, который не входит в комплект. В «Настройки» → «Режим планирования» выберите Quick Planning с ключом API модели или Instant Preview. «Сравнить способы планирования» показывает реальный статус обоих движков.',he:'נדרש שער JiuwenSwarm מקומי, שאינו כלול. בהגדרות → מצב תכנון בחרו Quick Planning עם מפתח API או Instant Preview. השוואת דרכי תכנון מציגה את הסטטוס האמיתי של שני המנועים.',zh:'它需要本地 JiuwenSwarm 网关（未内置）。请在“设置”→“规划模式”中选择带模型 API 密钥的 Quick Planning 或 Instant Preview。“比较规划方式”会显示两个引擎的真实状态。'}},
        {h:{en:'Can I undo a change?',ru:'Можно ли отменить изменение?',he:'אפשר לבטל שינוי?',zh:'可以撤销更改吗？'},p:{en:'Many changes can be undone: use Undo in the tool right after applying, or open History in the trip actions to restore an earlier version. Most plan changes show a preview and do nothing until you press Apply.',ru:'Многие изменения можно отменить: нажмите «Отменить» в инструменте сразу после применения или откройте «Историю» в действиях поездки, чтобы восстановить версию. Большинство изменений плана сначала показывают предпросмотр и ничего не делают до нажатия «Применить».',he:'שינויים רבים ניתנים לביטול: השתמשו בביטול בכלי מיד לאחר ההחלה, או פתחו היסטוריה בפעולות הטיול כדי לשחזר גרסה קודמת. רוב השינויים מציגים תצוגה מקדימה ולא פועלים עד לחיצה על החל.',zh:'许多更改都可以撤销：应用后立即在工具中点击“撤销”，或在旅行操作中打开“历史记录”恢复较早版本。大多数计划更改会先显示预览，只有点击“应用”才会生效。'}}
      ] }
  ];
  let helpState = { view:'home', topic:null, query:'' };

  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _loc() { const l = typeof getLocale === 'function' ? getLocale() : 'en'; return CHROME[l] ? l : 'en'; }
  function _t(k, d) { return typeof i18nT === 'function' ? i18nT(k, d) : d; }
  function _chrome() { const loc = _loc(); return CHROME[loc] || CHROME.en; }
  function _tx(v, loc) { if (v && typeof v === 'object') return v[loc] || v.en || ''; return v || ''; }
  function _pathChips(path) {
    if (!path || !path.length) return '';
    const sep = '<span class="help-path-sep" aria-hidden="true">›</span>';
    return `<div class="help-path">${path.map(p => `<span class="help-path-chip"><bdi>${_esc(p)}</bdi></span>`).join(sep)}</div>`;
  }
  function _articleById(id) { return ARTICLES.find(a => a.id === id) || null; }
  function _matchingArticles(q) {
    const nq = String(q || '').trim().toLowerCase();
    if (!nq) return ARTICLES;
    const loc = _loc();
    return ARTICLES.filter(a => {
      const hay = [_tx(a.title, loc), _tx(a.lead, loc), a.steps.map(s => _tx(s.h, loc) + ' ' + _tx(s.p, loc)).join(' '), _tx(a.note, loc), a.id, ...a.steps.flatMap(s => s.path || [])].join(' ').toLowerCase();
      return hay.includes(nq);
    });
  }
  function _navHtml() {
    const loc = _loc(), c = _chrome();
    const q = helpState.query.trim();
    const list = _matchingArticles(q);
    if (q) {
      return `<div class="help-nav-count" role="status">${list.length} ${_esc(c.results)}</div>` + (list.length
        ? list.map(a => `<button type="button" class="help-nav-item${helpState.view==='article'&&helpState.topic===a.id?' active':''}" onclick="helpOpenTopic('${a.id}')">${_esc(_tx(a.title, loc))}</button>`).join('')
        : `<div class="help-empty">${_esc(c.noResults)}</div>`);
    }
    const groups = {};
    ARTICLES.forEach(a => { (groups[a.cat] = groups[a.cat] || []).push(a); });
    let html = `<button type="button" class="help-nav-item${helpState.view==='home'?' active':''}" onclick="helpHome()">${_esc(c.home)}</button>`;
    Object.keys(CATS).forEach(cat => {
      const items = groups[cat] || [];
      if (!items.length) return;
      html += `<div class="help-nav-group">${_esc(CATS[cat][loc] || CATS[cat].en)}</div>`;
      html += items.map(a => `<button type="button" class="help-nav-item${helpState.view==='article'&&helpState.topic===a.id?' active':''}" onclick="helpOpenTopic('${a.id}')">${_esc(_tx(a.title, loc))}</button>`).join('');
    });
    return html;
  }
  function _homeHtml() {
    const loc = _loc(), c = _chrome();
    const tiles = c.tiles.map(([id, title, desc]) => `<button type="button" class="help-tile" onclick="helpOpenTopic('${id}')"><span class="help-tile-title">${_esc(title)}</span><span class="help-tile-desc">${_esc(desc)}</span><span class="help-tile-arrow" aria-hidden="true">›</span></button>`).join('');
    const faq = ARTICLES.find(a => a.id === 'faq');
    const faqItems = faq ? faq.steps.map(s => `<details class="help-faq"><summary>${_esc(_tx(s.h, loc))}</summary><p>${_esc(_tx(s.p, loc))}</p></details>`).join('') : '';
    return `<section class="help-home" data-testid="help-home">
      <div class="help-eyebrow">${_esc(c.home)}</div>
      <h2 class="help-home-title">${_esc(c.homeTitle)}</h2>
      <p class="help-lead">${_esc(c.homeSub)}</p>
      <div class="help-tiles">${tiles}</div>
      <h3 class="help-section-title">${_esc(c.popular)}</h3>
      <div class="help-faq-list">${faqItems}</div>
    </section>`;
  }
  function _searchHtml() {
    const loc = _loc(), c = _chrome();
    const q = helpState.query.trim();
    const list = _matchingArticles(q);
    return `<section class="help-search-results" data-testid="help-search-results">
      <div class="help-eyebrow">${_esc(c.search)}</div>
      <h2 class="help-home-title">${list.length} ${_esc(c.results)}: “${_esc(q)}”</h2>
      ${list.length ? `<div class="help-result-list">${list.map(a => `<button type="button" class="help-result" onclick="helpOpenTopic('${a.id}')"><span class="help-result-cat">${_esc(CATS[a.cat][loc] || CATS[a.cat].en)}</span><strong>${_esc(_tx(a.title, loc))}</strong><span class="help-result-desc">${_esc(_tx(a.lead, loc))}</span></button>`).join('')}</div>` : `<div class="help-empty big">${_esc(c.noResults)}</div>`}
    </section>`;
  }
  function _articleHtml(a) {
    const loc = _loc(), c = _chrome();
    const steps = a.steps.map((s, i) => `<div class="help-step"><div class="help-step-num" aria-hidden="true">${i + 1}</div><div class="help-step-body"><h3>${_esc(_tx(s.h, loc))}</h3>${_pathChips(s.path)}<p>${_esc(_tx(s.p, loc))}</p></div></div>`).join('');
    const related = ARTICLES.filter(x => x.id !== a.id && x.cat !== 'faq').slice(0, 2).map(x => `<button type="button" class="help-related-link" onclick="helpOpenTopic('${x.id}')">${_esc(_tx(x.title, loc))}</button>`).join('');
    return `<article class="help-article" data-testid="help-article">
      <div class="help-eyebrow">${_esc(CATS[a.cat][loc] || CATS[a.cat].en)}</div>
      <h2 class="help-article-title" id="helpArticleTitle" tabindex="-1">${_esc(_tx(a.title, loc))}</h2>
      <p class="help-lead">${_esc(_tx(a.lead, loc))}</p>
      <div class="help-steps">${steps}</div>
      ${a.note ? `<div class="help-callout"><strong>${_esc(_t('help.note','Good to know'))}</strong><span>${_esc(_tx(a.note, loc))}</span></div>` : ''}
      <div class="help-related"><h3 class="help-section-title">${_esc(c.related)}</h3><div class="help-related-links">${related}</div></div>
    </article>`;
  }
  function renderHelpModal() {
    const shell = document.getElementById('helpShell');
    const root = document.getElementById('helpContent');
    if (!root) return;
    const loc = _loc(), c = _chrome();
    const q = helpState.query.trim();
    if (shell) {
      shell.dataset.helpView = helpState.view;
      const back = document.getElementById('helpBackBtn');
      if (back) back.hidden = helpState.view !== 'article';
    }
    const title = document.getElementById('helpTitle');
    if (title) title.textContent = c.title;
    const closeBtn = document.getElementById('helpCloseBtn');
    if (closeBtn) { const closeLabel = loc === 'ru' ? 'Закрыть справку' : loc === 'he' ? 'סגירת העזרה' : loc === 'zh' ? '关闭帮助' : 'Close help'; closeBtn.setAttribute('aria-label', closeLabel); closeBtn.setAttribute('title', loc === 'ru' ? 'Закрыть (Esc)' : loc === 'he' ? 'סגירה (Esc)' : loc === 'zh' ? '关闭（Esc）' : 'Close (Esc)'); }
    const backBtn = document.getElementById('helpBackBtn');
    if (backBtn) backBtn.setAttribute('aria-label', c.back);
    const search = document.getElementById('helpSearch');
    if (search) { search.placeholder = c.search; search.setAttribute('aria-label', c.search); if (search.value !== helpState.query) search.value = helpState.query; }
    const feedbackBtn = document.getElementById('helpFeedbackBtn');
    if (feedbackBtn) {
      feedbackBtn.textContent = c.feedback || 'Feedback';
      feedbackBtn.setAttribute('aria-label', c.feedback || 'Feedback');
    }
    if (helpState.view === 'article' && helpState.topic) {
      const a = _articleById(helpState.topic);
      root.innerHTML = a ? _articleHtml(a) : _homeHtml();
    } else if (q) {
      root.innerHTML = _searchHtml();
    } else {
      root.innerHTML = _homeHtml();
    }
    const nav = document.getElementById('helpNav');
    if (nav) nav.innerHTML = _navHtml();
  }
  function openHelpModal() {
    helpState = { view:'home', topic:null, query:'' };
    openModal('helpModal');
    renderHelpModal();
  }
  function openHelp(topic) {
    helpState = { view: topic ? 'article' : 'home', topic: topic || null, query:'' };
    openModal('helpModal');
    renderHelpModal();
  }
  function closeHelpModal() { closeModal('helpModal'); }
  function helpHome() { helpState.view = 'home'; helpState.topic = null; renderHelpModal(); }
  function helpOpenTopic(id) {
    const a = _articleById(id);
    if (!a) return;
    helpState.view = 'article'; helpState.topic = id;
    renderHelpModal();
    const main = document.getElementById('helpContent');
    if (main) main.scrollTop = 0;
    const t = document.getElementById('helpArticleTitle');
    if (t) setTimeout(() => { try { t.focus({ preventScroll:true }); } catch (_) {} }, 20);
  }
  function helpBack() { helpState.view = 'home'; helpState.topic = null; renderHelpModal(); }
  function helpSearch(val) {
    helpState.query = String(val || '').slice(0, 80);
    if (helpState.view === 'article') helpState.view = 'home', helpState.topic = null;
    renderHelpModal();
    const s = document.getElementById('helpSearch');
    if (s) { try { s.focus({ preventScroll:true }); s.setSelectionRange(s.value.length, s.value.length); } catch (_) {} }
  }
  function helpOpenLanguageSettings() {
    closeHelpModal();
    if (typeof showSettingsModal === 'function') {
      showSettingsModal();
      setTimeout(() => {
        if (typeof settingsSelectPane === 'function') settingsSelectPane('region', '#settingsLanguage');
        else if (typeof settingsOpenLanguagePane === 'function') settingsOpenLanguagePane();
      }, 80);
    }
  }
  function helpOpenFeedback() {
    closeHelpModal();
    setTimeout(() => { if (typeof openFeedbackModal === 'function') openFeedbackModal(); }, 60);
  }
  window.HELP_CONTENT = ARTICLES;
  window.renderHelpModal = renderHelpModal;
  window.openHelpModal = openHelpModal;
  window.openHelp = openHelp;
  window.closeHelpModal = closeHelpModal;
  window.helpHome = helpHome;
  window.helpOpenTopic = helpOpenTopic;
  window.helpBack = helpBack;
  window.helpSearch = helpSearch;
  window.helpOpenLanguageSettings = helpOpenLanguageSettings;
  window.helpOpenFeedback = helpOpenFeedback;
})();
