/**
 * Antigravity App 简体中文 DOM 运行时汉化脚本
 * 特性：
 * - 非破坏性：仅翻译 UI 文本节点与 placeholder/title/aria-label 属性
 * - 物理隔离：自动跳过代码块、终端、编辑器、输入框与长段对话正文
 * - 实时切换：按 Ctrl + Alt + L 可随时在中文与原版英文之间无损切换
 */
(function () {
  "use strict";

  if (window.__ANTIGRAVITY_ZH_LOADED__) return;
  window.__ANTIGRAVITY_ZH_LOADED__ = true;

  // __DICT_PLACEHOLDER__ 将在打包时被 patcher.py 替换为 dict.json 的内容
  const DICT = /*__DICT_PLACEHOLDER__*/ { exact: {}, patterns: [] };

  const STORAGE_KEY = "antigravity_zh_enabled";
  let enabled = true;
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "0") enabled = false;
  } catch (_) {}

  const names = DICT.languages || {"zh-CN":"简体中文", en:"English"};
  const initial = DICT.defaultLanguage || "zh-CN";
  const preference = "antigravity_lang_" + initial;
  let language = initial === "en" ? "zh-CN" : initial;
  try {
    const saved = JSON.parse(window.localStorage.getItem(preference));
    if (saved && Object.hasOwn(names,saved.last) && saved.last !== "en") {
      language = saved.last;
      enabled = saved.on === true;
    } else if (initial !== "zh-CN") enabled = initial !== "en";
  } catch (_) { enabled = initial !== "en"; }

  const EXACT_MAP = Object.create(null);
  const EXACT_LOWER_MAP = Object.create(null);
  if (DICT && DICT.exact) {
    for (const [k, v] of Object.entries(DICT.exact)) {
      EXACT_MAP[k] = v;
      const lower = k.toLowerCase();
      if (!(lower in EXACT_LOWER_MAP)) {
        EXACT_LOWER_MAP[lower] = v;
      }
    }
  }

  const PATTERNS = [];
  if (DICT && Array.isArray(DICT.patterns)) {
    for (const item of DICT.patterns) {
      if (item && item.regex && typeof item.replace === "string") {
        try {
          PATTERNS.push({
            re: new RegExp(item.regex, item.flags || ""),
            replace: item.replace,
          });
        } catch (_) {}
      }
    }
  }

  const SKIP_TAGS = new Set([
    "SCRIPT",
    "STYLE",
    "NOSCRIPT",
    "CODE",
    "PRE",
    "KBD",
    "SAMP",
    "VAR",
    "SVG",
    "TEXTAREA",
    "INPUT",
    "CANVAS",
    "IFRAME",
  ]);

  const SKIP_SELECTOR = [
    "pre",
    "code",
    "kbd",
    ".monaco-editor",
    ".cm-editor",
    ".xterm",
    ".terminal",
    "[contenteditable]:not([contenteditable='false'])",
    "[contenteditable='true']",
    "[data-user-content]",
    "[data-command-id]",
    "[data-file-name]",
    "[data-project-name]",
    "[data-skill-name]",
    "[data-plugin-name]",
    "[data-conversation-title]",
    "[translate='no']",
    "[data-no-i18n]",
    "[data-message-author-role]",
    "[data-message-content]",
    "[data-message-body]",
    "[data-file-path]",
    ".markdown-body",
    ".markdown-renderer",
    ".prose",
    "[data-code]",
    "[data-line-number]",
    "[data-diff-line]",
    "[data-line-content]",
    "[data-code-line]",
    ".diff-line-content",
    ".blob-code",
    ".diff-line",
    ".view-lines",
    ".hljs",
    ".shiki",
    ".font-mono",
    ".diff-code",
    "[role='textbox'][contenteditable]",
  ].join(",");

  const ATTRS = ["placeholder", "title", "aria-label"];

  // 保存原始文本以便 Ctrl+Alt+L 无损切换回英文
  const originalTextMap = new WeakMap();
  const originalAttrMap = new WeakMap();

  function looksLikeCodeOrPath(text) {
    if (text.length > 100) return true;
    if (/^[a-zA-Z]:\\|^\/[a-zA-Z0-9._-]+|^https?:\/\//.test(text)) return true;
    if (/^[a-z0-9_.-]+\.[a-z]{1,6}$/i.test(text) && !EXACT_MAP[text]) return true;
    return false;
  }

  function modelText(value) {
    if (/^(no model selected|no models available|loading models(?:\.\.\.|…))$/i.test(value)) {
      return EXACT_LOWER_MAP[value.toLowerCase()] || value;
    }
    return value.replace(/^Orchestrator(?= |$)/, "调度模型")
      .replace(/^(调度模型 )?((?:Gemini|Claude|GPT) [\w. -]+?) (Extra High|High|Medium|Low)$/,
        (_, prefix, model, effort) => (prefix || "") + model + " " + EXACT_MAP[effort]);
  }

  function translateLabel(key) {
    const voice = /^([A-Za-z]+), voice (\d+) of (\d+)$/.exec(key);
    if (voice) return voice[1] + "，第 " + voice[2] + " 个声音，共 " + voice[3] + " 个";
    const category = /^See more in (.+)$/.exec(key);
    if (category) return "查看更多：" + (EXACT_MAP[category[1]] || category[1]);
    const shortcut = /^(?:Add shortcut for|Remove shortcut (.+?) for) (.+)$/.exec(key);
    if (shortcut) {
      const action = EXACT_LOWER_MAP[shortcut[2].toLowerCase()] || shortcut[2];
      return shortcut[1] ? `移除“${action}”的快捷键 ${shortcut[1]}` : `为“${action}”添加快捷键`;
    }
    const prefixes = {
      "Where the agent runs, current: ": "智能体运行位置，当前为",
      "Select project, current: ": "选择项目，当前为",
      "Select model, current: ": "选择模型，当前为",
      "Agent permissions preset selector, current: ": "智能体权限预设，当前为",
      "Install ": "安装 ",
      "More actions for ": "更多操作：",
      "Details for ": "查看详情：",
    };
    for (const [prefix, label] of Object.entries(prefixes)) {
      if (!key.startsWith(prefix)) continue;
      const value = key.slice(prefix.length);
      if (prefix === "Select model, current: ") {
        return (/^No model|^Loading models/i.test(value) ? "选择模型，" : label) + modelText(value);
      }
      const localize = prefix.startsWith("Where") || prefix.startsWith("Agent");
      return label + (localize && EXACT_MAP[value] || value);
    }
  }

  function translateQuota(key) {
    const match = /^(You have used some of your (weekly|5-hour) limit, it will fully refresh in|You have hit your weekly limit, it refreshes in|You have hit your weekly limit, the 5-hour limit does not currently apply\. Your weekly limit will fully refresh in) (\d+ (?:days?|hours?|minutes?|seconds?)(?:, \d+ (?:days?|hours?|minutes?|seconds?))*)\.( If on a supported paid plan, you can use AI credits in the interim or upgrade to a higher tier\.)?$/.exec(key);
    if (!match) return;
    const units = {day:"天", hour:"小时", minute:"分钟", second:"秒"};
    const time = match[3].split(", ").map(part => {
      const [count, unit] = part.split(" ");
      return count + " " + units[unit.replace(/s$/, "")];
    }).join(" ");
    if (match[2]) {
      const period = match[2] === "weekly" ? "每周" : "5 小时";
      return period + "配额已使用一部分，将在 " + time + "后全部恢复。";
    }
    const extra = match[1].includes("does not currently apply") ? "5 小时限额暂不适用。" : "";
    const plan = match[4] ? "在此期间，符合条件的付费套餐用户可以使用 AI 点数或升级套餐。" : "";
    return "本周配额已用尽。" + extra + "每周配额将在 " + time + "后恢复。" + plan;
  }

  const units = {
    s:"秒", sec:"秒", second:"秒", m:"分钟", min:"分钟", minute:"分钟",
    h:"小时", hr:"小时", hour:"小时", d:"天", day:"天", w:"周", week:"周",
    mo:"个月", month:"个月", y:"年", year:"年",
  };
  const activities = new Map([
    ["explored", "已探索"], ["ran commands", "执行了命令"], ["ran command", "执行了命令"],
    ["edited files", "编辑了文件"], ["edited file", "编辑了文件"],
    ["created files", "创建了文件"], ["read files", "读取了文件"],
  ]);

  function translateStatus(key) {
    const left = /^(\d{1,3}(?:\.\d+)?)% left$/.exec(key);
    if (left && Number(left[1]) <= 100) return "剩余 " + left[1] + "%";
    const reset = /^Resets in ((?:\d+[wdhms] *)+)$/.exec(key);
    if (reset) return reset[1].replace(/[wdhms]/g, unit => units[unit]) + "后重置";
    const steps = /^(\d+(?:\/\d+)?) steps?(?:\. (Show|Hide) plan)?$/i.exec(key);
    if (steps) return steps[1] + " 个步骤" + (steps[2] ? (/show/i.test(steps[2]) ? "，显示计划" : "，隐藏计划") : "");
    const duration = /^(?:Worked for (.+)|(.+) ago)$/.exec(key);
    if (duration) {
      const value = duration[1] || duration[2];
      const token = /(\d+(?:\.\d+)?)\s*(months?|minutes?|seconds?|hours?|weeks?|years?|days?|mins?|secs?|hrs?|mo|[smhdwy])/g;
      if (!value.includes("#") && /^#(?:,?\s*#)*$/.test(value.replace(token, "#"))) {
        const time = Array.from(value.matchAll(token), m => m[1] + (units[m[2]] || units[m[2].slice(0,-1)])).join(" ");
        return duration[1] ? "已用时 " + time : time + "前";
      }
    }
    const parts = key.toLowerCase().split(/,\s*(?:and )?| and /);
    if (parts.every(part => activities.has(part))) return parts.map(part => activities.get(part)).join("、");
  }

  const scheduleWords = new Map(Object.entries({
    at:"时间", on:"星期", "on the":"日期", week:"周", weeks:"周",
    day:"天", days:"天", hour:"小时", hours:"小时", month:"月", months:"月", Every:"每",
    Days:"星期", Time:"时间", Prompt:"任务提示词", Name:"名称",
  }));
  const weekdayNames = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];
  const weekdayShort = "一二三四五六日";
  function weekdayButton(key, el) {
    if (!/^[MTWFS](?:[a-z]{1,2}\.?)?$/i.test(key)) return;
    const button = el?.closest?.('button[aria-pressed],[role="button"][aria-pressed]');
    if (!button) return;
    const label = button.getAttribute("aria-label") || button.getAttribute("title");
    const index = weekdayNames.findIndex((name, i) =>
      label === name || label === EXACT_MAP[name] || label === "星期" + weekdayShort[i]);
    if (index >= 0 && weekdayNames[index].toLowerCase().startsWith(key.replace(/\.$/, "").toLowerCase())) {
      return weekdayShort[index];
    }
  }

  function inSchedule(el) {
    return el?.ownerDocument?.querySelector?.(
      localizedSelector('[aria-label="How often"],[aria-label="运行频率"],[aria-label="Repeat unit"],[aria-label="重复单位"]'));
  }
  const selectors = new Map();
  function localizedSelector(base) {
    if (language==="zh-CN") return base;
    const id=language+base;
    if (!selectors.has(id)) {
      const local=base.replace(/aria-label="([^"]+)"/g,(all,name)=>{
        const label=DICT.packs[language][name];
        return label ? 'aria-label='+JSON.stringify(label) : all;
      });
      selectors.set(id,base+","+local);
    }
    return selectors.get(id);
  }
  const pickerBase = '[role="listbox"][aria-label="Mentions"],[role="listbox"][aria-label="提及"],[role="listbox"][aria-label="Actions"],[role="listbox"][aria-label="操作"]';
  const commandDescriptions = new Map(Object.entries(DICT.commandDescriptions || {}));
  const marketplace = new Map(Object.entries(DICT.marketplace || {}));
  const mentionLabels = new Set(["Rules", "Conversations", "Conversation", "Browse", "Browse rules", "Browse files", "Search conversations"]);
  const actionLabels = new Map(Object.entries({
    Created:"已创建", Edited:"已编辑", Deleted:"已删除", Searched:"已搜索",
    Ran:"已运行", Read:"已读取", "Worked for":"已用时", step:"个步骤", steps:"个步骤",
  }));

  // The operation label and the file link can be in separate wrappers.
  function nearbyControl(el, selector) {
    let container = el;
    for (let depth = 0; container && depth < 4; depth++, container = container.parentElement) {
      if (container.tagName === "BODY") break;
      if (container.querySelector?.(selector)) return true;
    }
    return false;
  }

  function isCodeText(el) {
    // Review can render plain spans next to a comment button instead of <code>.
    // Stop at the file header to avoid excluding the toolbar and file sidebar.
    const review = el.closest?.(localizedSelector('[aria-label="Review Changes" i],[aria-label="审查更改"]'));
    if (review) {
      for (let row = el; row && row !== review; row = row.parentElement) {
        if (row.querySelector(localizedSelector('[aria-label="Toggle file diff" i],[aria-label="展开或折叠文件差异"]'))) break;
        if (row.querySelector(localizedSelector('[aria-label="Add inline comment" i],[aria-label="添加行内评论"]'))) return true;
      }
    }
    if (typeof window.getComputedStyle !== "function") return false;
    const style = window.getComputedStyle(el);
    return /monospace|consolas|courier|menlo|cascadia|mono\b/i.test(style.fontFamily)
      && !el.closest('button,[role="button"],[role="status"],time');
  }

  // React can render a counter, its unit and surrounding text as separate nodes.
  // Read adjacent labels only. Never rebuild a row or replace its name/link nodes.
  function translateFragment(node, raw) {
    const key = raw.trim();
    const before = node.previousSibling;
    const after = node.nextSibling;
    if (!before && !after) return;
    if (key === "URL" && /^(Workforce Identity Federation|员工身份联合)$/.test(before?.textContent?.trim())) {
      return "网址，请使用此选项。";
    }
    if (/^(?:days?|cookies?|tokens?\)?|active conversations?\.|conversations? as read)$/.test(key)
        && /\d$/.test(before?.textContent?.trim() || "")) {
      const unit = key.startsWith("day") ? "天" :
        key.startsWith("cookie") ? "个 Cookie" :
        key.startsWith("token") ? "个令牌" + (key.endsWith(")") ? ")" : "") :
        key.startsWith("active") ? "个活跃对话。" : "个对话标为已读";
      return raw.replace(key, unit);
    }
    if (key === "Marked" && /^\d+$/.test(after?.textContent?.trim())) return raw.replace(key,"已将");
    if (key === "including" && /^\d+$/.test(after?.textContent?.trim())) return raw.replace(key,"及其中的");
    if (key === "Use" && /^(Fola|Arlo|Cleo|Finn|Gero|Lora|Neno|Olin|Tari)$/.test(after?.textContent?.trim())) return raw.replace(key,"使用");
    if (key === "left" && /^\d+(?:\.\d+)?%$/.test(before?.textContent?.trim())) return raw.replace(key,"剩余");
    if (key === "% left" && /^\d+(?:\.\d+)?$/.test(before?.textContent?.trim())) return raw.replace(key,"% 剩余");
    if (key === "Resets in" && /^\d+[wdhms]/.test(after?.textContent?.trim())) return raw.replace(key,"重置倒计时");
    if (/^(?:Resets in|重置倒计时)$/.test(before?.textContent?.trim()) && /^(?:\d+[wdhms] *)+$/.test(key)) {
      return raw.replace(key, () => key.replace(/[wdhms]/g, unit => units[unit]));
    }
    if (key === "Models within this group:" && /^(?:Claude|Gemini|GPT) /.test(after?.textContent?.trim())) {
      return raw.replace(key, "本组模型：");
    }
  }

  function translateString(raw, isLabel = false, el = null) {
    if (!raw || typeof raw !== "string") return raw;
    const trimmed = raw.trim();
    if (!trimmed) return raw;
    // Only known UI strings and the specific settings diagnostic can exceed 100 characters.
    if (trimmed.length > 1024) return raw;
    // Search status labels may end with a word joiner to repeat announcements.
    const key = trimmed.replace(/[\u2060\u200b]+$/g, "").replace(/\s+/g, " ");
    if (!key || key.startsWith("/") || /^[a-z]:[\\/]/i.test(key) && !key.includes("parsing user config:")) return raw;
    // This listbox contains both @ references and / commands, including user-defined skills.
    const pickerSelector = localizedSelector(pickerBase);
    if (el?.closest?.(pickerSelector) && !el.matches?.(pickerSelector)) {
      if (commandDescriptions.has(key)) return raw.replace(trimmed, () => language==="zh-CN" ? commandDescriptions.get(key) : DICT.packs[language][key] || key);
      if (!mentionLabels.has(key) && !/Google Drive plugin|^or paste Drive links/.test(key)) return raw;
    }
    if (el?.closest?.('a[href*="/c/"]')) return raw;
    if (typeof DICT.conversationMenu?.[key] === "string" && el?.closest?.('[role="menuitem"]')) {
      return raw.replace(trimmed, () => DICT.conversationMenu[key]);
    }
    const location = el?.ownerDocument?.location;
    if (language !== "zh-CN") {
      const pack = DICT.packs[language];
      const menu = el?.closest?.('[role="menuitem"]');
      const market = /^\/customizations(?:\/?$|\/(?:marketplaces|plugins)\/)/.test(location?.pathname || "");
      if (!isLabel && key !== "Details" && !marketplace.has(key) &&
          el?.closest?.('a[href*="/customizations/plugins/"],a[href*="/customizations/marketplaces/"]')) return raw;
      const allowed = Object.hasOwn(EXACT_MAP,key) ||
        (menu && Object.hasOwn(DICT.conversationMenu || {},key)) ||
        (market && marketplace.has(key)) ||
        (Object.hasOwn(DICT.driveDetails || {},key) && /^\/customizations\/marketplaces\/antigravity-plugins-official\/plugins\/gdrive\/?$/.test(location?.pathname || "")) ||
        (Object.hasOwn(DICT.settingsDescriptions || {},key) && (/[?&]settingsOpen=true(?:&|$)/.test(location?.search || "") ||
          /^\/customizations\/installed\/?$/.test(location?.pathname || "")));
      if (allowed && Object.hasOwn(pack,key)) return raw.replace(trimmed, () => pack[key]);
      if (language==="ar") {
        const alias = {"Keyboard shortcuts":"Keyboard Shortcuts","Font size":"Font Size","This computer":"This Computer"}[key];
        if (alias && Object.hasOwn(pack,alias)) return pack[alias];
        if (market && /^See \d+ more$/.test(key)) return "عرض المزيد ("+key.split(" ")[1]+")";
        if (el?.closest?.(".select-none:has(.home-greeting-mark),h1,h2")) {
          const greeting = trimmed.replace(/^Welcome back, (.+)\. Where should we pick up\?$/, "مرحبًا بعودتك يا $1، من أين نتابع؟")
            .replace(/^Hey (.+), what should we build today\?$/, "أهلًا يا $1، ماذا نبني اليوم؟")
            .replace(/^Good to see you, (.+)\. What's next\?$/, "سعدت برؤيتك يا $1، ما الخطوة التالية؟");
          if (greeting!==trimmed) return greeting;
        }
      }
      if (isLabel && /^(Skills & Rules|Custom Agents) \d+$/.test(key))
        return raw.replace(/^.*(?= \d+$)/, name => pack[name] || name);
      const relative = /^(\d+)(mo|[smhdwy])(?: ago)?$/.exec(key);
      if (relative && (key.endsWith(" ago") || el?.closest?.("time") || nearbyControl(el,'a[href*="/c/"]'))) {
        const unit = {s:"second",m:"minute",h:"hour",d:"day",w:"week",mo:"month",y:"year"}[relative[2]];
        return new Intl.RelativeTimeFormat(language,{style:"short"}).format(-Number(relative[1]),unit);
      }
      if (scheduleWords.has(key) && inSchedule(el)) {
        const unit = {hours:"hour",days:"day",weeks:"week",months:"month"}[key];
        if (unit) return new Intl.NumberFormat(language,{style:"unit",unit,unitDisplay:"long"}).formatToParts(2).find(part=>part.type==="unit")?.value || raw;
        return pack[key] || raw;
      }
      const remaining = /^(\d{1,3}(?:\.\d+)?)% left$/.exec(key);
      if (remaining && Number(remaining[1])<=100 && pack.Remaining) return pack.Remaining+" "+remaining[1]+"%";
      const count = /^(\d+(?:\/\d+)?) steps?$/.exec(key);
      if (count && pack.steps) return count[1]+" "+pack.steps;
      const duration = /^(Worked for|Resets in) ((?:\d+[wdhms] *)+)$/.exec(key);
      if (duration && pack[duration[1]]) {
        const value = duration[2].replace(/(\d+)([wdhms])/g,(_,n,u)=>
          new Intl.NumberFormat(language,{style:"unit",unit:{w:"week",d:"day",h:"hour",m:"minute",s:"second"}[u],unitDisplay:"short"}).format(Number(n)));
        return pack[duration[1]]+" "+value;
      }
      if (/^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)$/.test(key) && inSchedule(el)) {
        return new Intl.DateTimeFormat(language,{weekday:"short",timeZone:"UTC"}).format(new Date("2024-01-0"+(1+["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].indexOf(key))+"T12:00Z"));
      }
      return raw;
    }
    if (typeof DICT.settingsDescriptions?.[key] === "string" &&
        (/[?&]settingsOpen=true(?:&|$)/.test(location?.search || "") ||
         /^\/customizations\/installed\/?$/.test(location?.pathname || ""))) {
      return raw.replace(trimmed, () => DICT.settingsDescriptions[key]);
    }
    if (typeof DICT.driveDetails?.[key] === "string" && /^\/customizations\/marketplaces\/antigravity-plugins-official\/plugins\/gdrive\/?$/.test(location?.pathname || "")) {
      return raw.replace(trimmed, () => DICT.driveDetails[key]);
    }
    if (key === "Drive" && el?.closest?.('[role="menuitem"]')) return raw.replace(key,"Google 云端硬盘");
    if (key.startsWith("Models within this group: ")) {
      const names = key.slice("Models within this group: ".length).split(", ");
      return raw.replace(trimmed, () => "本组模型：" + names.map(name => name.replace(/^Orchestrator \(([^()]+)\)$/, "调度模型（$1）")).join("、"));
    }
    if (!isLabel && /^(?:New$|Orchestrator\b|Gemini |Claude |GPT )/.test(key)) {
      const row = el?.closest?.('[role="menuitem"],[role="menuitemradio"],button');
      if (row && (/^(?:Gemini |Claude |GPT |Orchestrator|调度模型)/.test(row.textContent?.trim() || "") ||
          /^Select model, current: |^选择模型，当前为/.test(row.getAttribute?.("aria-label") || ""))) {
        return raw.replace(trimmed, () => key === "New" ? "新模型" : modelText(key));
      }
    }
    if (!isLabel && (marketplace.has(key) || key === "New") &&
        /^\/customizations(?:\/?$|\/(?:marketplaces|plugins)\/)/.test(el?.ownerDocument?.location?.pathname || "")) {
      return raw.replace(trimmed, () => key === "New" ? "新上架" : marketplace.get(key));
    }
    if (!isLabel && key !== "Details" &&
        el?.closest?.('a[href*="/customizations/plugins/"],a[href*="/customizations/marketplaces/"]')) return raw;
    const weekday = !isLabel && weekdayButton(key, el);
    if (weekday) return raw.replace(trimmed, weekday);
    const ordinal = /^([1-9]|[12]\d|3[01])(?:st|nd|rd|th)$/.exec(key);
    if (scheduleWords.has(key) || ordinal) {
      if (!inSchedule(el)) return raw;
      return raw.replace(trimmed, ordinal ? ordinal[1] + " 日" : scheduleWords.get(key));
    }
    let translated = EXACT_MAP[key] ?? EXACT_LOWER_MAP[key.toLowerCase()];
    if (translated === undefined && key.length <= 100) translated = translateStatus(key);
    if (translated === undefined && actionLabels.has(key) && (isLabel ||
        (key === "Searched" && (el?.nextElementSibling || el?.parentElement?.nextElementSibling)) ||
        el?.closest?.('button,[role="button"],[role="status"],[aria-expanded],[data-tool-call]') ||
        nearbyControl(el, 'button,[role="button"]'))) {
      translated = actionLabels.get(key);
    }
    if (translated === undefined && /^\d+(?:mo|[smhdwy])$/.test(key) &&
        (el?.closest?.("time") || nearbyControl(el, 'a[href*="/c/"]'))) {
      translated = translateStatus(key + " ago");
    }
    if (translated === undefined && isLabel && /^(Skills & Rules|Custom Agents) \d+$/.test(key)) {
      translated = key.replace(/^.*(?= \d+$)/, name => EXACT_MAP[name]);
    }
    if (translated === undefined && isLabel) translated = translateLabel(key);
    if (translated === undefined && key.startsWith("You have ")) translated = translateQuota(key);
    if (translated === undefined && trimmed.startsWith("failed to get load code assist response:")) {
      const request = /^failed to get load code assist response:\s+(Post "[^"\r\n]+"):\s+(.+)$/s.exec(trimmed);
      if (request) {
        const reason = request[2] === "context canceled" ? "请求已取消" :
          request[2] === "context deadline exceeded" ? "请求超时" : request[2];
        translated = "未能获取 Code Assist 响应：" + reason + "（" + request[1] + "）";
      }
    }
    if (translated === undefined && trimmed.includes("parsing user config:")) {
      const error = /^(.+[\\/]config\.json): parsing user config: proto:\s*syntax error \(line (\d+):(\d+)\): unexpected token (.+)$/.exec(trimmed);
      if (error) translated = error[1] + "：解析用户配置时出现语法错误（第 " + error[2] + " 行，第 " + error[3] + " 列），遇到意外的标记 " + error[4];
    }
    if (translated === undefined) {
      if (looksLikeCodeOrPath(trimmed)) return raw;
      // Never apply the generic "Open ..." or "Search ... " fallback to prose.
      if (!isLabel && /^(Open|Search)\s/.test(key) &&
          !el?.closest?.('button,[role="button"],[role="menuitem"],[role="option"]')) return raw;
      for (let i = 0; i < PATTERNS.length; i++) {
        const { re, replace } = PATTERNS[i];
        if (re.test(trimmed)) {
          translated = trimmed.replace(re, replace);
          break;
        }
      }
    }

    if (translated === undefined || translated === trimmed) return raw;
    // 保留前后空白
    const leading = raw.slice(0, raw.indexOf(trimmed));
    const trailing = raw.slice(raw.indexOf(trimmed) + trimmed.length);
    return leading + translated + trailing;
  }

  function shouldSkipElement(el) {
    if (!el || el.nodeType !== Node.ELEMENT_NODE) return false;
    if (SKIP_TAGS.has(el.tagName)) return true;
    if (el.closest && el.closest(SKIP_SELECTOR)) return true;
    return false;
  }

  function processTextNode(node) {
    translateNode(node);
    const el=node.parentElement;
    if (!rtlState || !el?.toggleAttribute || el.closest(SKIP_SELECTOR)) return;
    // Use the whole label, including split numeric units and slash prefixes.
    const label=el.childElementCount===0 ? el.textContent.trim() : "";
    el.toggleAttribute("data-ag-latin", Boolean(label && /[a-z0-9\u3400-\u9fff]/i.test(label)
      && !/[\u0590-\u08ff\u2067]/.test(label)));
  }

  function translateNode(node) {
    if (!node || node.nodeType !== Node.TEXT_NODE) return;
    const parent = node.parentElement;
    if (!parent || shouldSkipElement(parent)) return;

    const current = node.nodeValue;
    const previous = originalTextMap.get(node);
    if (previous && current !== previous.translation) originalTextMap.delete(node);
    if (!current || !current.trim()) return;

    if (!enabled) {
      const orig = originalTextMap.get(node);
      if (orig) {
        node.nodeValue = orig.source;
        originalTextMap.delete(node);
      }
      return;
    }

    if (originalTextMap.has(node) || parent.closest?.('a[href*="/c/"]')) return;
    const source = current;
    // Skill identifiers such as "automation" can also be dictionary words.
    // A scope badge follows the identifier on project settings cards.
    if (/^[a-z][\w.-]*$/i.test(source) && EXACT_LOWER_MAP[source.toLowerCase()]) {
      const badge = node.nextElementSibling || parent.nextElementSibling;
      const scope = badge?.textContent?.trim();
      const cleanScope=scope?.replace(/[\u2067\u2069]/g,"");
      if (cleanScope && (/^(?:Global|Workspace|全局|工作区)$/.test(cleanScope) ||
          [DICT.packs?.[language]?.Global, DICT.packs?.[language]?.Workspace].includes(cleanScope))) return;
    }
    if (parent.tagName === "STRONG" || parent.tagName === "B") {
      const prefix = parent.previousSibling?.textContent?.trim().replace(/[\u2067\u2069]/g,"");
      if (prefix === "Permanently delete" || prefix === "永久删除" || (prefix && prefix === DICT.packs?.[language]?.["Permanently delete"])) return;
    }
    const next = (language==="zh-CN" ? translateFragment(node,source) : undefined) ?? translateString(source, false, parent);
    if (next !== source && !isCodeText(parent)) {
      const translation=language==="ar" ? "\u2067"+next+"\u2069" : next;
      originalTextMap.set(node, { source, translation });
      if (node.nodeValue !== translation) {
        node.nodeValue = translation;
      }
    }
  }

  function processElementAttrs(el) {
    if (!el || el.nodeType !== Node.ELEMENT_NODE) return;
    if (el.tagName === "SCRIPT" || el.tagName === "STYLE" || el.tagName === "SVG") return;
    if (el.closest && el.closest("[data-no-i18n],.monaco-editor,.cm-editor,.xterm")) return;
    if (el.closest?.(SKIP_SELECTOR) || el.closest?.('a[href*="/c/"]')) return;

    let saved = originalAttrMap.get(el);
    for (let i = 0; i < ATTRS.length; i++) {
      const attr = ATTRS[i];
      const curVal = el.getAttribute(attr);
      if (saved && saved[attr] && curVal !== saved[attr].translation) delete saved[attr];
      if (!curVal) continue;

      if (!enabled) {
        if (saved && attr in saved) {
          el.setAttribute(attr, saved[attr].source);
          delete saved[attr];
        }
        continue;
      }

      if (saved && attr in saved) continue;
      const sourceVal = curVal;
      const nextVal = translateString(sourceVal, true, el);
      if (nextVal !== sourceVal) {
        if (!saved) {
          saved = {};
          originalAttrMap.set(el, saved);
        }
        saved[attr] = { source: sourceVal, translation: nextVal };
        if (curVal !== nextVal) {
          el.setAttribute(attr, nextVal);
        }
      }
    }
  }

  function walkSubtree(root) {
    if (!root) return;
    if (root.nodeType === Node.TEXT_NODE) {
      processTextNode(root);
      return;
    }
    if (root.nodeType !== Node.ELEMENT_NODE && root.nodeType !== Node.DOCUMENT_NODE) {
      return;
    }

    if (root.nodeType === Node.ELEMENT_NODE) {
      processElementAttrs(root);
      if (shouldSkipElement(root)) return;
    }

    const walker = document.createTreeWalker(
      root,
      NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT,
      {
        acceptNode(node) {
          if (node.nodeType === Node.ELEMENT_NODE) {
            if (SKIP_TAGS.has(node.tagName)) {
              // INPUT / TEXTAREA 的 placeholder 仍需要翻译，但跳过其内部子节点
              if (node.tagName === "INPUT" || node.tagName === "TEXTAREA") {
                processElementAttrs(node);
              }
              return NodeFilter.FILTER_REJECT;
            }
            return NodeFilter.FILTER_ACCEPT;
          }
          return NodeFilter.FILTER_ACCEPT;
        },
      }
    );

    let current = walker.nextNode();
    while (current) {
      if (current.nodeType === Node.TEXT_NODE) {
        processTextNode(current);
      } else if (current.nodeType === Node.ELEMENT_NODE) {
        processElementAttrs(current);
      }
      current = walker.nextNode();
    }
  }

  const pendingRoots = new Set();
  let rafScheduled = false;

  function scheduleWalk(node) {
    if (!node) return;
    pendingRoots.add(node);
    if (!rafScheduled) {
      rafScheduled = true;
      window.requestAnimationFrame(() => {
        rafScheduled = false;
        const roots = Array.from(pendingRoots);
        pendingRoots.clear();
        for (const r of roots) {
          if (document.contains(r) || r === document.body || r === document.documentElement) {
            walkSubtree(r);
          }
        }
      });
    }
  }

  function showToast(msg) {
    try {
      const id = "__ag_zh_toast__";
      let el = document.getElementById(id);
      if (!el) {
        el = document.createElement("div");
        el.id = id;
        el.setAttribute("data-no-i18n", "1");
        Object.assign(el.style, {
          position: "fixed",
          right: "16px",
          bottom: "16px",
          zIndex: "2147483647",
          padding: "8px 14px",
          borderRadius: "8px",
          background: "rgba(24, 24, 27, 0.92)",
          color: "#fff",
          fontSize: "13px",
          fontFamily: "system-ui, -apple-system, 'Microsoft YaHei', sans-serif",
          boxShadow: "0 4px 16px rgba(0,0,0,0.3)",
          transition: "opacity 0.25s ease",
          pointerEvents: "none",
        });
        document.body.appendChild(el);
      }
      el.style.right = enabled && language==="ar" ? "auto" : "16px";
      el.style.left = enabled && language==="ar" ? "16px" : "auto";
      el.dir = "ltr";
      el.textContent = msg;
      el.style.opacity = "1";
      clearTimeout(el.__timer);
      el.__timer = setTimeout(() => {
        el.style.opacity = "0";
      }, 1800);
    } catch (_) {}
  }

  // Use native bidi layout so caret positions, pointer hit tests and glyphs
  // stay correct. Install only while Arabic is active, including on reload.
  let rtlState = null;
  function syncDirection() {
    const html = document.documentElement;
    if (!html) return;
    if (!enabled || language !== "ar") {
      if (!rtlState) return;
      rtlState.style.remove();
      document.querySelectorAll("[data-ag-latin]").forEach(el=>el.removeAttribute("data-ag-latin"));
      for (const [name,old] of rtlState.attributes) {
        if (html.getAttribute(name)!==(name==="dir"?"rtl":"ar")) continue;
        if (old===null) html.removeAttribute(name);
        else html.setAttribute(name,old);
      }
      rtlState=null;
      return;
    }
    if (rtlState) return;
    const style = document.createElement("style");
    style.textContent = `
      html:root, html:root body, html:root :is(#root,#app,body > [role="dialog"],
        [role="menu"],[role="menubar"],[role="listbox"],[role="tablist"],
        [role="navigation"],[role="tooltip"],[data-radix-popper-content-wrapper]) {
        direction:rtl !important; text-align:start;
      }
      html:root :is(.text-left,th:not([align]),[role="menuitem"],[role="option"],label) {
        text-align:start !important;
      }
      html:root .text-right { text-align:end !important; }
      /* Windows caption controls have a fixed hit area. Keep the OS order. */
      html:root .fixed.top-0.right-0.flex.items-center.justify-end { direction:ltr !important; }
      html:root body:has(.fixed.top-0.right-0.flex.items-center.justify-end)
        .absolute.left-0.top-0.flex.items-center.shrink-0.z-50 {
        left:auto !important; right:96px !important;
      }
      html:root .absolute.right-0.z-50.flex.items-center.shrink-0:has(.agy-button-icon-lg) {
        right:auto !important; left:32px !important; direction:ltr;
      }
      html:root button.agy-button.absolute.top-4.right-4 { right:auto; left:1rem; }
      html:root [role="switch"] { direction:ltr !important; scale:-1 1; }
      html:root .agy-button:has(> span.text-sm > span[class~="mx-0.5"]),
      html:root [data-ag-latin]:not(:has(*)):not([dir="rtl"]) {
        direction:ltr !important; unicode-bidi:isolate;
      }
      html:root :is(div,span,p,small,h1,h2,h3)[data-ag-latin]:not(.text-center):not(:has(*)) {
        text-align:right;
      }
      html:root .agy-sidebar-row .ml-2 { margin-left:0; margin-right:.5rem; }
      html:root .agy-row-actions.absolute.right-1 { right:auto; left:.25rem; padding-left:0; padding-right:1.5rem; }
      html:root :has(> input[placeholder]) > .absolute[class*="left-"]:not(.inset-0) {
        left:auto !important; right:0.65rem !important;
      }
      html:root :has(> .absolute[class*="left-"]) > input[placeholder] {
        padding-inline-start:2rem !important;
      }
      html:root .mr-auto:not(.ml-auto) { margin-inline-end:auto; margin-inline-start:0; }
      html:root .ml-auto:not(.mr-auto) { margin-inline-start:auto; margin-inline-end:0; }
      html:root :is(aside,nav,[role="navigation"],[data-sidebar="sidebar"]).left-0 {
        left:auto !important; right:0 !important;
      }
      html:root :is(aside,[data-sidebar="sidebar"]).right-0:not(.left-0) {
        right:auto !important; left:0 !important;
      }
      html:root :is(.lucide-chevron-left,.lucide-chevron-right,.lucide-arrow-left,
        .lucide-arrow-right,[data-icon="chevron-right"],[data-icon="chevron-left"],
        [data-icon="arrow-left"],[data-icon="arrow-right"]) { scale:-1 1; }
      html:root :is([contenteditable="true"],[contenteditable="plaintext-only"],
        [role="textbox"],textarea,input:not([type]),input[type="text"],input[type="search"],
        [data-message-content],[data-message-body],.markdown-body,.markdown-renderer,.prose,
        [data-user-content],[data-conversation-title],[data-project-name]) {
        unicode-bidi:plaintext; text-align:start;
      }
      html:root :is(pre,code,kbd,samp,var,.monaco-editor,.cm-editor,.xterm,.terminal,
        .view-lines,.diff-line,.diff-code,.blob-code,.font-mono,.hljs,.shiki,
        [data-code],[data-code-line],[data-line-content],[data-diff-line],
        [data-file-path],[data-file-name],[data-command-id],[data-plugin-name],
        [data-skill-name],[data-shortcut],input[type="url"],input[type="email"],
        input[type="password"],input[type="number"],input[type="tel"],[dir="ltr"]:is(bdi,span,small)) {
        direction:ltr !important; unicode-bidi:isolate !important; text-align:left !important;
      }
      html:root :is(.monaco-editor,.cm-editor,.xterm,.terminal) * {
        direction:ltr !important; text-align:left !important;
      }`;
    rtlState={style,attributes:["dir","lang"].map(name=>[name,html.getAttribute(name)])};
    html.setAttribute("dir","rtl");
    html.setAttribute("lang","ar");
    (document.head || html).appendChild(style);
  }

  function selectLanguage(code) {
    if (!Object.hasOwn(names,code)) return;
    enabled = false;
    walkSubtree(document.body);
    enabled = code !== "en";
    if (enabled) language = code;
    syncDirection();
    if (enabled) walkSubtree(document.body);
    try {
      window.localStorage.setItem(preference,JSON.stringify({last:language,on:enabled}));
    } catch (_) {}
    showToast("Antigravity Lang · "+names[code]+"  (Ctrl+Alt+K)");
  }

  function openLanguages() {
    const id = "__ag_lang_menu__";
    const existing = document.getElementById(id);
    if (existing?.open) { existing.close(); return; }
    existing?.remove();
    const dialog = document.createElement("dialog");
    dialog.id = id;
    dialog.dir=enabled && language==="ar" ? "rtl" : "ltr";
    dialog.setAttribute("data-no-i18n","1");
    dialog.setAttribute("aria-label","Antigravity Lang");
    dialog.style.cssText = "margin:auto;padding:22px;background:#101a22;color:#eefaff;border:1px solid #36515d;border-radius:18px;max-height:85vh;overflow:auto;width:min(490px,90vw);box-shadow:0 20px 70px #0009";
    const title = document.createElement("strong");
    const coverageTitle = !enabled ? "Fixed UI strings" : language==="zh-CN"
      ? DICT.coverageLabel : DICT.packs[language]["Fixed UI strings"];
    title.textContent = "Antigravity Lang · "+(coverageTitle || "Fixed UI strings");
    const close = document.createElement("button");
    close.textContent = "×";
    close.style.cssText="float:inline-end;color:inherit;font-size:20px;cursor:pointer";
    close.onclick=()=>dialog.close();
    const grid = document.createElement("div");
    grid.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:6px;margin-top:18px";
    for (const [code,label] of Object.entries(names)) {
      const btn=document.createElement("button");
      const current=code===(enabled?language:"en");
      btn.lang=code;
      btn.dir="auto";
      btn.textContent=label;
      const stats=document.createElement("small");
      stats.dir="ltr";
      stats.style.cssText="display:block;margin-top:4px;opacity:.8;font-variant-numeric:tabular-nums";
      stats.textContent=DICT.coverage[code];
      btn.append(stats);
      btn.autofocus=current;
      btn.setAttribute("aria-pressed",String(current));
      btn.style.cssText="border-radius:8px;cursor:pointer;padding:11px 4px;font:14px system-ui;"+(current?"background:#70e3c6;color:#082e29":"background:#233540;color:#eefaff");
      btn.onclick=()=>{dialog.close();selectLanguage(code);};
      grid.append(btn);
    }
    dialog.append(close,title,grid);
    dialog.onclose=()=>dialog.remove();
    document.body.append(dialog);
    dialog.showModal();
  }

  function start() {
    if (!document.body) {
      window.addEventListener("DOMContentLoaded", start, { once: true });
      return;
    }

    syncDirection();
    if (enabled) {
      walkSubtree(document.body);
    }

    const observer = new MutationObserver((mutations) => {
      if (!enabled) return;
      for (let i = 0; i < mutations.length; i++) {
        const m = mutations[i];
        if (m.type === "characterData") {
          scheduleWalk(m.target);
        } else if (m.type === "attributes") {
          processElementAttrs(m.target);
        } else if (m.type === "childList") {
          for (let j = 0; j < m.addedNodes.length; j++) {
            scheduleWalk(m.addedNodes[j]);
          }
        }
      }
    });

    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ATTRS,
    });

    // 快捷键 Ctrl + Alt + L 实时切换中/英文
    window.addEventListener("keydown", (e) => {
      if (e.repeat || !e.ctrlKey || !e.altKey || e.shiftKey || e.metaKey || e.getModifierState?.("AltGraph")) return;
      const key = e.code || ("Key"+e.key.toUpperCase());
      if (key!=="KeyK" && key!=="KeyL") return;
      e.preventDefault();
      if (key==="KeyK") openLanguages();
      else selectLanguage(enabled ? "en" : language);
    });
  }

  start();
})();
