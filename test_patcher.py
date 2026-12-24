import json
import tempfile
from patcher import MARKET_PATH
from patcher import interactive_menu, main
import shutil
import subprocess
import unittest
from unittest.mock import patch
from pathlib import Path

from asar_util import AsarError, build_asar_from_dict, read_file_from_asar
from patcher import PRELOAD, PRELOAD_START, build_runtime_js, is_asar_patched, patch_asar, prompt_select_asar, restore_asar


@unittest.skipUnless(shutil.which("node"), "需要 Node.js 才能测试运行时")
class RuntimeTests(unittest.TestCase):
    def test_model_load_error(self):
        script = build_runtime_js().decode().replace(
            "  start();\n})();",
            "  globalThis.api = [translateString,processTextNode,()=>enabled=false];\n})();",
        )
        test = r"""
const assert = require('node:assert/strict');
const [tr,text,disable] = api;
const post = 'Post "https://daily-cloudcode-pa.googleapis.com/v1internal:loadCodeAssist"';
const prefix = 'failed to get load code assist response: ' + post + ': ';
const source = prefix + 'context canceled';
const el = {nodeType:1,tagName:'DIV'};
const node = {nodeType:3,parentElement:el,nodeValue:source};
text(node);
assert.equal(node.nodeValue,'未能获取 Code Assist 响应：请求已取消（'+post+'）');
assert.equal(tr('Error Loading Models'),'模型加载失败');
assert.equal(tr('Select model, current: No Model Selected',true),'选择模型，尚未选择模型');
assert.equal(tr('No Model Selected'),'尚未选择模型');
assert.equal(tr(prefix+'context deadline exceeded'),'未能获取 Code Assist 响应：请求超时（'+post+'）');
assert.equal(tr(prefix+'HTTP 503'),'未能获取 Code Assist 响应：HTTP 503（'+post+'）');
assert.equal(tr('context canceled'),'context canceled');
assert.equal(tr(post),post);
const code = {nodeType:3,parentElement:{...el,tagName:'CODE'},nodeValue:source};
text(code);
assert.equal(code.nodeValue,source);
disable(); text(node);
assert.equal(node.nodeValue,source);
"""
        setup = "globalThis.window={}; globalThis.Node={TEXT_NODE:3,ELEMENT_NODE:1};\n"
        subprocess.run(["node"], input=(setup+script+test).encode(), check=True)

    def test_login_page(self):
        script = build_runtime_js().decode().replace(
            "  start();\n})();",
            "  globalThis.api = [processTextNode,processElementAttrs,()=>enabled=false];\n})();",
        )
        test = r"""
const assert = require('node:assert/strict');
const [text,attrs,disable] = api;
const link = 'https://cloud.google.com/iam/docs/workforce-identity-federation';
const url = 'https://auth.cloud.google/signin/locations/global/workforcePools/...';
const element = tagName => ({tagName,nodeType:1,getAttribute(k){return this[k]},setAttribute(k,v){this[k]=v}});
const anchor = Object.assign(element('A'),{href:link});
const input = Object.assign(element('INPUT'),{'aria-label':'Workforce Identity Federation URL',placeholder:url,value:''});
const label = (parentElement,nodeValue)=>({parentElement,nodeValue,nodeType:3});
const row = element('DIV');
const parts = [label(row,'Use this option if your administrator has provided you with a Google Cloud '),
               label(anchor,'Workforce Identity Federation'),label(row,' URL')];
Object.defineProperty(anchor,'textContent',{get:()=>parts[1].nodeValue});
parts[2].previousSibling=anchor;
const original=parts.map(n=>n.nodeValue);
parts.forEach(text); attrs(input); attrs(anchor);
assert.equal(parts.map(n=>n.nodeValue).join(''),'如果管理员已提供 Google Cloud 员工身份联合网址，请使用此选项。');
assert.equal(input['aria-label'],'员工身份联合网址');
assert.equal(input.placeholder,url);
assert.equal(input.value,'');
assert.equal(anchor.href,link);
disable(); parts.forEach(text); attrs(input);
assert.deepEqual(parts.map(n=>n.nodeValue),original);
assert.equal(input['aria-label'],'Workforce Identity Federation URL');
"""
        setup = "globalThis.window={}; globalThis.Node={TEXT_NODE:3,ELEMENT_NODE:1};\n"
        subprocess.run(["node"], input=(setup+script+test).encode(), check=True)

    def test_settings_and_plugin_display(self):
        script = build_runtime_js().decode().replace(
            "  start();\n})();",
            "  globalThis.api = [translateString, DICT];\n})();",
        )
        test = r"""
const assert = require('node:assert/strict');
const [tr,dict] = api;
const settings = {ownerDocument:{location:{search:'?a=1&settingsOpen=true&settingsScreen=Project'}}};
const installed = {ownerDocument:{location:{pathname:'/customizations/installed'}}};
for (const [en,zh] of Object.entries(dict.settingsDescriptions)) {
  assert.equal(tr(en,false,installed),zh);
  assert.equal(tr(en+' custom',false,installed),en+' custom');
  assert.equal(tr(en,false,{ownerDocument:{location:{pathname:'/customizations/installed-other'}}}),en);
}
for (const id of ['/automation','/ui-plugin-navigation','/theme','android-cli-plugin','Swarm']) {
  assert.equal(tr(id,false,installed),id);
}
const drive = {ownerDocument:{location:{pathname:'/customizations/marketplaces/antigravity-plugins-official/plugins/gdrive'}}};
for (const [map,where,other] of [[dict.settingsDescriptions,settings,drive],[dict.driveDetails,drive,settings]]) {
  for (const [en,zh] of Object.entries(map)) {
    assert.equal(tr(en,false,where),zh);
    assert.equal(tr(en,false,other),en);
    assert.equal(tr(en),en);
  }
}
for (const id of ['aws-hk','/gdrive','Google Drive','android-cli','Drive']) assert.equal(tr(id),id);
for (const n of [0,3.5,100]) assert.equal(tr(n+'% left'),'剩余 '+n+'%');
assert.equal(tr('Resets in 17h 10m'),'17小时 10分钟后重置');
assert.equal(tr('Resets in 1d 3h'),'1天 3小时后重置');
assert.equal(tr('Models within this group: Gemini Neon, Orchestrator (Carbon)'),'本组模型：Gemini Neon、调度模型（Carbon）');
assert.equal(tr('Search Hosts...',true),'搜索主机…');
assert.equal(tr('Search shortcuts...',true),'搜索快捷键…');
for (const name of 'Fola Arlo Cleo Finn Gero Lora Neno Olin Tari'.split(' ')) {
  assert.equal(tr('Use '+name),'使用 '+name);
}
"""
        subprocess.run(["node"], input=("globalThis.window={};\n"+script+test).encode(), check=True)

    def test_marketplace(self):
        script = build_runtime_js().decode().replace(
            "  start();\n})();",
            "  globalThis.api = [translateString, processTextNode, () => enabled = false];\n})();",
        )
        cards = json.loads(MARKET_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(set(c["id"] for c in cards)), len(cards))
        self.assertGreaterEqual(len(cards), 165)
        test = r"""
const assert = require('node:assert/strict');
const [translate, processText, disable] = api;
globalThis.Node = {TEXT_NODE:3,ELEMENT_NODE:1};
const el = pathname => ({ownerDocument:{location:{pathname}},nodeType:1,tagName:'SPAN'});
const market = el('/customizations');
const nodes = cards.map(({en,zh,id}) => {
  const node = {nodeType:3,parentElement:market,nodeValue:en};
  processText(node);
  assert.equal(node.nodeValue,zh,id);
  assert.equal(translate(en,false,el('/customizations/marketplaces/demo')),zh);
  for (const path of ['/c/demo','/customizations/installed','/settings']) {
    assert.equal(translate(en,false,el(path)),en,id);
  }
  return node;
});
assert.equal(translate('New',false,market),'新上架');
assert.equal(translate('Canva',false,market),'Canva');
disable();
nodes.forEach((node,i) => {processText(node);assert.equal(node.nodeValue,cards[i].en)});
"""
        source = "globalThis.window = {};\n" + script + "\nconst cards=" + json.dumps(cards) + ";\n" + test
        subprocess.run(["node"], input=source.encode(), check=True)

    def test_settings_and_language_switch(self):
        script = build_runtime_js().decode().replace(
            "  start();\n})();",
            "  globalThis.api = [translateString, processTextNode, processElementAttrs, () => enabled = false];\n})();",
        )
        test = r"""
const assert = require('node:assert/strict');
const [translate, text, attrs, disable] = api;
assert.equal(translate('For Turn'), '本轮对话');
assert.equal(translate('Agent Edits'), '智能体的修改');
assert.equal(translate('View Split Diff'), '并排查看差异');
assert.equal(translate('Hide Whitespace Changes'), '隐藏空白字符变更');
assert.equal(translate('Collapse All'), '全部折叠');
assert.equal(translate('Add inline comment',true), '添加行内评论');
assert.equal(translate('Match whole word',true), '全字匹配');
const picker = {closest: selector => selector.includes('listbox')};
for (const id of ['plan','browser','schedule','plugin','swarm','theme','automation','/plan','/custom-command']) {
  assert.equal(translate(id,false,picker), id);
}
assert.equal(translate('Plan carefully before executing a task.',false,picker),'执行任务前先制订详细计划。');
assert.equal(translate('Plan carefully before executing a task.'),'Plan carefully before executing a task.');
assert.equal(translate('Enter API key',true),'输入 API 密钥');
const menuItem = {closest: s => s === '[role="menuitem"]'};
for (const [en,zh] of Object.entries({
  'Pin This Conversation':'置顶此对话','Pin Entire Project':'置顶整个项目',
  'Unpin This Conversation':'取消置顶此对话','Unpin Entire Project':'取消置顶整个项目',
  'Conversation Name':'对话名称','Conversation ID':'对话 ID','Project Name':'项目名称'
})) {
  assert.equal(translate(en,false,menuItem),zh);
  assert.equal(translate(en,true,menuItem),zh);
  assert.equal(translate(en),en);
}
assert.equal(translate('Welcome to Antigravity'),'欢迎使用 Antigravity');
assert.equal(translate('Continue with Google',true),'使用 Google 账号登录');
assert.equal(translate('Use enterprise SSO'),'使用企业单点登录（SSO）');
assert.equal(translate('Workforce Identity Federation URL',true),'员工身份联合网址');
assert.equal(translate('Sign in with SSO'),'使用 SSO 登录');
assert.equal(translate('Having trouble? Let us know'),'遇到问题？请告诉我们');
const loginURL = 'https://auth.cloud.google/signin/locations/global/workforcePools/...';
assert.equal(translate(loginURL,true),loginURL);
assert.equal(translate('URL'),'URL');
assert.equal(translate('Local Permissions'),'本机权限');
assert.equal(translate('Remote Permissions'),'远程权限');
assert.equal(translate('From settings'),'来自设置');
assert.match(translate('Your This Computer setting'),/本机权限预设/);
assert.match(translate('Your This Computer setting',true),/本机权限预设/);
assert.equal(translate('Your MyProject setting'),'Your MyProject setting');
assert.equal(translate('Agent permissions preset selector, current: Request Review',true),'智能体权限预设，当前为请求审查');
const modelRow = {closest:s=>s.startsWith('[role="menuitem"]') ? {textContent:'Orchestrator Gemini Neon High New'} : null};
assert.equal(translate('Thinking effort'),'推理强度');
assert.match(translate('For most deep reasoning and complex problems'),/深入推理/);
assert.equal(translate('New',false,modelRow),'新模型');
assert.equal(translate('New'),'新建');
assert.equal(translate('Orchestrator',false,modelRow),'调度模型');
assert.equal(translate('Gemini Neon High',false,modelRow),'Gemini Neon 高');
assert.equal(translate('Gemini Neon High'),'Gemini Neon High');
assert.equal(translate('Select model, current: Orchestrator Gemini Neon Extra High',true),'选择模型，当前为调度模型 Gemini Neon 超高');
assert.equal(translate('Run all commands without restrictions.'),'不受限制地运行所有命令。');
assert.equal(translate('Required to create: title, instructions'),'请填写标题和任务说明后再创建');
assert.equal(translate('at'),'at');
const schedule = {ownerDocument:{querySelector:s=>s.includes('重复单位')}};
for (const [key, expected] of Object.entries({at:'时间', on:'星期',week:'周', hours:'小时',month:'月','on the':'日期','1st':'1 日','23rd':'23 日','28th':'28 日'})) {
  assert.equal(translate(key,false,schedule),expected);
  assert.equal(translate(key),key);
}
for (const [i, day] of ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].entries()) {
  const short = '一二三四五六日'[i];
  for (const label of [day,'星期'+short]) {
    const toggle = {closest:s=>s.includes('aria-pressed') ? {getAttribute:()=>label} : null};
    assert.equal(translate(day[0],false,toggle),short);
    assert.equal(translate(day.slice(0,3),false,toggle),short);
    assert.equal(translate(day[0]),day[0]);
  }
}
assert.equal(translate('See 9 more'),'再查看 9 项');
assert.equal(translate('More actions for plan',true),'更多操作：plan');
assert.equal(translate('Worked for 2m 35s'),'已用时 2分钟 35秒');
assert.equal(translate('4/4 steps. Show plan'),'4/4 个步骤，显示计划');
assert.equal(translate('9h ago'),'9小时前');
assert.equal(translate('Explored, ran commands, edited files'),'已探索、执行了命令、编辑了文件');
assert.equal(translate('Created'),'Created');
assert.equal(translate('Searched',false,{nextElementSibling:{}}),'已搜索');
assert.equal(translate('Searched for a user-provided name'),'Searched for a user-provided name');
assert.equal(translate('Open this file for me'),'Open this file for me');
assert.equal(translate('Worked for #'),'Worked for #');
assert.equal(translate('plan',true,picker),'plan');
assert.equal(translate('Created',false,{closest:s=>s.includes('button')}),'已创建');
assert.equal(translate('Created',false,{parentElement:{querySelector:s=>s.includes("button")}}),'已创建');
assert.equal(translate('3mo',false,{parentElement:{querySelector:s=>s.includes("/c/")}}),'3个月前');
assert.equal(translate('3mo'),'3mo');
assert.equal(translate('Worked for 3m yesterday'),'Worked for 3m yesterday');
assert.equal(translate('Worked for 3m 4s'),'已用时 3分钟 4秒');
for (const value of ['Worked for my team','2h ago I wrote this','Created report.md','C:\\work\\Plan','/mnt/project','@drive:notes','Firebase']) {
  assert.equal(translate(value),value);
}
assert.equal(translate('PROJECTS'), '项目');
assert.equal(translate('Sort Conversations'), '对话排序');
assert.equal(translate('Manual Order'), '手动排序');
assert.equal(translate('Open File'), '打开文件');
assert.equal(translate('Commands'), '命令');
assert.equal(translate('Marked 1 conversation as read'), '已将 1 个对话标为已读');
assert.equal(translate('Marked 12 conversations as read'), '已将 12 个对话标为已读');
assert.equal(translate('Commands',false,picker), 'Commands');
assert.equal(translate('Show Pull Requests'), '显示拉取请求');
for (const [source, expected] of Object.entries({
  'Repo':'代码仓库', '7 days':'7 天', '14 days':'14 天', '21 days':'21 天',
  'Show Automations':'显示自动化任务', 'Show Plugins':'显示插件',
  'Worktree':'工作树', 'Pull Requests':'拉取请求', 'Pin Project':'置顶项目',
  'Copy Project Name':'复制项目名称', 'Show in File Explorer':'在文件资源管理器中显示',
  'Plugin: android-cli-plugin':'插件：android-cli-plugin',
  '172 / 20,000 tokens (0.9%)':'172 / 20,000 个令牌 (0.9%)',
  '(172 tokens) 0.9%':'（172 个令牌） 0.9%',
  'Feedback Type':'反馈类型','Bug Report':'报告问题','Submit':'提交',
  'Describe the bug you encountered...':'请描述你遇到的问题…',
  'Send feedback as test@example.org':'使用 test@example.org 发送反馈',
  'Browser Actuation Permissions':'浏览器操作权限','Download files':'下载文件',
  'Cookies by Site':'按网站管理 Cookie','Search sites...':'搜索网站…',
  '1 cookie':'1 个 Cookie','12 cookies':'12 个 Cookie','example.org':'example.org',
  'Extra High':'超高',"Choose Antigravity's Voice":'选择 Antigravity 的声音',
  'Fola':'Fola','Use Fola':'使用 Fola','Clear and friendly':'清晰亲切'
})) assert.equal(translate(source),expected,source);
assert.match(translate("Cookies the built-in browser stores for each site. Deleting a site's cookies usually signs you out of it. Other site data (local storage, IndexedDB, cache) is cleared only by Browsing data → Clear."),/退出该网站.*IndexedDB/);
assert.match(translate('Automatically pin conversations when you send a message. Unpin as needed to keep your Pinned list focused.'),/自动置顶/);
assert.equal(translate('Search for commands...',true), '搜索命令…');
assert.equal(translate('Search for commands…',true), '搜索命令…');
assert.equal(translate('Collapse All Folders'), '折叠所有文件夹');
assert.equal(translate('Expand All Folders'), '展开所有文件夹');
assert.equal(translate('Provide Feedback'), '提交反馈');
assert.equal(translate('Download Diagnostics'), '下载诊断信息');
assert.equal(translate('Toggle Between Light/Dark Themes'), '切换浅色与深色主题');
assert.equal(translate('Connect to SSH Host...'), '连接到 SSH 主机…');
assert.equal(translate('No results found\u2060'), '未找到匹配结果');
assert.equal(translate('Search for files in the project...', true), '搜索项目中的文件…');
assert.equal(translate('Search or enter a URL', true), '搜索或输入网址');
assert.equal(translate('Search tabs, files and more', true), '搜索标签页、文件等');
assert.equal(translate('Hey Alex Li!'), '你好，Alex Li！');
assert.equal(translate("Let's tailor the experience for you. What best describes your work?"), '为了给你推荐合适的设置，请选择最符合你工作内容的类别。');
assert.equal(translate('Data & Analytics'), '数据与分析');
assert.equal(translate('Create a Project'), '创建项目');
assert.equal(translate('Not now'), '暂不');
assert.match(translate('Projects serve as your workspace where your agents work. Each project has its own file scope and permissions. Get started by creating your first project.'), /文件访问范围和权限.*第一个项目/);
assert.match(translate('Show how full the context window is next to the send button. Click it for a breakdown and to see your model quota.'), /上下文窗口.*模型配额/);
assert.equal(translate('Models & Usage'), '模型与用量');
assert.equal(translate('Open links in'), '链接打开方式');
assert.equal(translate('Add shortcut for Open Settings', true), '为“打开设置”添加快捷键');
assert.equal(translate('Remove shortcut Ctrl+K for Open Conversation Picker', true), '移除“打开对话选择器”的快捷键 Ctrl+K');
assert.equal(translate('Select project, current: Chat', true), '选择项目，当前为Chat');
assert.equal(translate('Hey Lee, what should we build today?'), '你好，Lee，今天想做点什么？');
assert.equal(translate('your Google AI Studio key'), '你的 Google AI Studio 密钥');
assert.match(translate('You have used some of your 5-hour limit, it will fully refresh in 4 hours, 1 minute.'), /5 小时配额.*4 小时 1 分钟/);
assert.match(translate('You have hit your weekly limit, the 5-hour limit does not currently apply. Your weekly limit will fully refresh in 1 day, 4 hours.'), /暂不适用.*1 天 4 小时/);
assert.equal(translate('Automatically prompt you to restart the app when a new update is available.  When disabled, you can check for updates manually from the app menu.'),
             '有新版本时自动提示重启应用。关闭此选项后，可从应用菜单手动检查更新。');
const diagnostic = 'C:\\test\\config.json: parsing user config: proto: syntax error (line 9:2): unexpected token "customThemeSeedsLight"';
assert.match(translate(diagnostic), /第 9 行，第 2 列.*"customThemeSeedsLight"/);
const longMessage = 'Open ' + 'a'.repeat(120);
assert.equal(translate(longMessage), longMessage);
const el = {nodeType:1, tagName:'DIV', placeholder:'Search settings',
            getAttribute(k){return this[k]}, setAttribute(k,v){this[k]=v}};
const node = {nodeType:3, parentElement:el, nodeValue:'Voice'};
const fragments = [
  [' URL', {previousSibling:{textContent:'员工身份联合'}}, '网址，请使用此选项。'],
  [' URL', {previousSibling:{textContent:'Workforce Identity Federation'}}, '网址，请使用此选项。'],
  ['Use ', {nextSibling:{textContent:'Tari'}}, '使用 '],
  ['Resets in ', {nextSibling:{textContent:'17h 4m'}}, '重置倒计时 '],
  ['17h 4m', {previousSibling:{textContent:'重置倒计时 '}}, '17小时 4分钟'],
  ['% left', {previousSibling:{textContent:'0'}}, '% 剩余'],
  [' cookies', {previousSibling:{textContent:'12'}}, ' 个 Cookie'],
  [' days', {previousSibling:{textContent:'21'}}, ' 天'],
  ['including ', {nextSibling:{textContent:'2'}}, '及其中的 '],
  [' active conversations.', {previousSibling:{textContent:'2'}}, ' 个活跃对话。'],
  ['automation', {nextElementSibling:{textContent:'全局'}}, 'automation'],
  ['theme', {nextElementSibling:{textContent:'Global'}}, 'theme'],
  ['Plugin', {parentElement:{...el,tagName:'STRONG',previousSibling:{textContent:'永久删除 '}}}, 'Plugin']
].map(([source,context,expected])=>{
  const item = {nodeType:3,parentElement:el,nodeValue:source,...context};
  text(item);
  assert.equal(item.nodeValue,expected);
  return [item,source];
});
const panel = {};
const line = {...el, parentElement:panel, closest:s=>s.includes('Review Changes') ? panel : null,
              querySelector:s=>s.includes('添加行内评论') ? {} : null};
for (const value of ['Find','For Turn','Collapse All','import','copy','README.md']) {
  const body = {nodeType:3,parentElement:line,nodeValue:value};
  text(body);
  assert.equal(body.nodeValue,value);
}
window.getComputedStyle = () => ({fontFamily:'Consolas, monospace'});
const code = {nodeType:3,parentElement:{...el,closest:()=>null},nodeValue:'import'};
text(code);
assert.equal(code.nodeValue,'import');
delete window.getComputedStyle;
text(node);
attrs(el);
assert.equal(el.placeholder, '搜索设置');
assert.equal(node.nodeValue, '语音');
node.nodeValue = 'Queued messages';
text(node);
assert.equal(node.nodeValue, '消息排队');
disable();
for (const [item,source] of fragments) {
  text(item);
  assert.equal(item.nodeValue,source);
}
text(node);
attrs(el);
assert.equal(node.nodeValue, 'Queued messages');
assert.equal(el.placeholder, 'Search settings');
"""
        setup = "globalThis.window = {}; globalThis.Node = {ELEMENT_NODE:1, TEXT_NODE:3};\n"
        subprocess.run(["node"], input=(setup + script + test).encode(), check=True)


class EntryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "app.asar"
        self.files = {
            "package.json": b'{"name":"antigravity","main":"dist/main.js"}',
            "dist/utils.js": b"({ preload: path_1.default.join(__dirname, 'preload.js') })",
            PRELOAD: b"// original",
            "dist/catcherPreload.js": b"// guest",
        }

    def test_single_install_selection(self):
        with patch("patcher.find_antigravity_asars", return_value=[self.path]), patch("builtins.print"):
            for answer in ("", "1", " 1 "):
                with self.subTest(answer=answer), patch("builtins.input", return_value=answer):
                    self.assertEqual(prompt_select_asar(), self.path)

    def test_preload_update_restore(self):
        build_asar_from_dict(self.path, self.files)
        original = self.path.read_bytes()
        self.assertEqual(is_asar_patched(self.path), (False, [PRELOAD]))
        for _ in range(2):
            patch_asar(self.path, force_ignore_running=True)
            self.assertEqual(is_asar_patched(self.path), (True, [PRELOAD]))
            script = read_file_from_asar(self.path, PRELOAD)
            self.assertTrue(script.startswith(self.files[PRELOAD]))
            self.assertEqual(script.count(PRELOAD_START), 1)
            self.assertEqual(read_file_from_asar(self.path, "dist/catcherPreload.js"), b"// guest")
        restore_asar(self.path, force_ignore_running=True)
        self.assertEqual(self.path.read_bytes(), original)

    def test_native_update_dialog(self):
        menu = b'const label = "Check for Updates";'
        self.files["dist/updater.js"] = menu + b"const opts = {title: 'Check for Updates',\r\n message: 'No updates available'};"
        build_asar_from_dict(self.path, self.files)
        for _ in range(2):
            patch_asar(self.path, force_ignore_running=True)
            self.assertEqual(read_file_from_asar(self.path, "dist/updater.js"),
                             menu + "const opts = {title: '检查更新',\r\n message: '当前已是最新版本'};".encode())
        restore_asar(self.path, force_ignore_running=True)
        self.assertEqual(read_file_from_asar(self.path, "dist/updater.js"), self.files["dist/updater.js"])

    def test_unrecognized_preload(self):
        self.files["dist/utils.js"] = b""
        build_asar_from_dict(self.path, self.files)
        with self.assertRaises(AsarError):
            patch_asar(self.path, force_ignore_running=True)
        self.assertFalse(self.path.with_suffix(".asar.bak").exists())

    def test_html_priority(self):
        self.files["index.html"] = b"<head></head>"
        build_asar_from_dict(self.path, self.files)
        patch_asar(self.path, force_ignore_running=True)
        self.assertEqual(is_asar_patched(self.path), (True, ["index.html"]))
        self.assertEqual(read_file_from_asar(self.path, PRELOAD), self.files[PRELOAD])
        restore_asar(self.path, True)
        self.assertEqual(self.path.read_bytes(), self.path.with_suffix(".asar.bak").read_bytes())


class RestoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "resources" / "app.asar"
        self.path.parent.mkdir()
        (Path(tmp.name)/"Antigravity.exe").touch()
        self.bak = self.path.with_suffix(".asar.bak")
        self.files = {"package.json": b'{"name":"antigravity","version":"2.42.0","main":"other.js"}',
                      "index.html": b"<head></head>", "other.js": b"v1"}
        build_asar_from_dict(self.path, self.files)
        self.original = self.path.read_bytes()
        patch_asar(self.path, force_ignore_running=True)
        self.patched = self.path.read_bytes()

    def unchanged(self):
        self.assertEqual(self.path.read_bytes(), self.patched)
        self.assertEqual(self.bak.read_bytes(), self.original)
        self.assertFalse(list(self.path.parent.glob("*.tmp")))

    def test_missing_backup(self):
        self.bak.unlink()
        with self.assertRaises(FileNotFoundError):
            restore_asar(self.path, True)
        self.assertEqual(self.path.read_bytes(), self.patched)

    def test_corrupt_or_patched_backup(self):
        for data in [b"", self.original[:-1], self.original[:-1]+b"2", self.patched]:
            with self.subTest(length=len(data)):
                self.bak.write_bytes(data)
                with self.assertRaises(AsarError):
                    restore_asar(self.path, True)
                self.assertEqual(self.path.read_bytes(), self.patched)
                self.assertEqual(self.bak.read_bytes(), data)

    def test_other_build_same_entrypoints(self):
        build_asar_from_dict(self.bak, {**self.files,"other.js": b"v2"})
        with self.assertRaises(AsarError):
            restore_asar(self.path, True)
        with self.assertRaises(AsarError):
            patch_asar(self.path, force_ignore_running=True)
        self.assertEqual(self.path.read_bytes(), self.patched)

    def test_official_upgrade(self):
        build_asar_from_dict(self.path, {**self.files,"other.js": b"v2"})
        newer = self.path.read_bytes()
        with self.assertRaises(AsarError):
            restore_asar(self.path, True)
        self.assertEqual(self.path.read_bytes(), newer)
        patch_asar(self.path, force_ignore_running=True)
        restore_asar(self.path, True)
        self.assertEqual(self.path.read_bytes(), newer)
        self.assertEqual(self.bak.read_bytes(), newer)

    def test_running(self):
        with patch("patcher.is_antigravity_running", return_value=True):
            with self.assertRaises(RuntimeError):
                restore_asar(self.path)
        self.unchanged()

    def test_interrupted_copy(self):
        def interrupt(src, out):
            out.write(src.read(12))
            raise OSError("disk full")
        with patch("patcher.shutil.copyfileobj", side_effect=interrupt):
            with self.assertRaises(OSError):
                restore_asar(self.path, True)
        self.unchanged()

    def test_short_write(self):
        with patch("patcher.shutil.copyfileobj", return_value=None):
            with self.assertRaises(AsarError):
                restore_asar(self.path, True)
        self.unchanged()

    def test_locked_destination(self):
        with patch("patcher.os.replace", side_effect=PermissionError("locked")):
            with self.assertRaises(PermissionError):
                restore_asar(self.path, True)
        self.unchanged()

    @patch("patcher._exe_version",return_value="2.42.0.0")
    def test_menu_and_repeated_restore(self, version):
        with patch("patcher.is_antigravity_running", return_value=False), patch("builtins.print"):
            with patch("builtins.input",side_effect=["2","0"]):
                self.assertEqual(interactive_menu(self.path),0)
            self.assertEqual(self.path.read_bytes(),self.original)
            self.assertEqual(main(["restore","--asar",str(self.path)]),0)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.bak.read_bytes(), self.original)


class LocationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'语言 测试'
        self.path=self.root/'resources/app.asar'
        self.path.parent.mkdir(parents=True)
        self.exe=self.root/'Antigravity.exe'
        self.exe.write_bytes(b'not an exe')
        self.files={'package.json':b'{"name":"antigravity","version":"2.42.0","main":"main.js"}',
                    'main.js':b'x','index.html':b'<head></head>'}
        build_asar_from_dict(self.path,self.files)

    def test_fake_exe(self):
        import patcher
        self.assertIsNone(patcher.resolve_asar_path(str(self.exe)))

    @patch('patcher._exe_version',return_value='2.42.0.0')
    def test_manual(self, version):
        import patcher
        for item in (self.root,self.path.parent,self.path,self.exe):
            self.assertEqual(patcher.resolve_asar_path(str(item)),self.path)
        other=self.root/'Uninstall Antigravity.exe'
        other.touch()
        self.assertIsNone(patcher.resolve_asar_path(str(other)))
        version.return_value='2.30.0.0'
        self.assertIsNone(patcher.resolve_asar_path(str(self.path)))

    @patch('patcher._exe_version',return_value='2.42.0.0')
    def test_wrong_package(self, version):
        import patcher
        for raw in [b'broken',b'{}',self.files['package.json'].replace(b'antigravity',b'anotherapp')]:
            build_asar_from_dict(self.path,dict(self.files,**{'package.json':raw}))
            self.assertIsNone(patcher.resolve_asar_path(str(self.root)))
        build_asar_from_dict(self.path,self.files)
        self.path.write_bytes(self.path.read_bytes()[:-1])
        self.assertIsNone(patcher.resolve_asar_path(str(self.exe)))
        self.path.write_bytes(b'broken archive')
        self.assertIsNone(patcher.resolve_asar_path(str(self.exe)))
        self.assertFalse(self.path.with_suffix('.asar.bak').exists())

    @patch('patcher._exe_version',return_value='2.42.0.0')
    def test_discovery_and_ambiguity(self, version):
        import patcher
        with patch('patcher._install_roots',return_value=[self.root,self.root]):
            self.assertEqual(patcher.find_antigravity_asars(),[self.path])
            second=self.root/'app-2.42.0'
            shutil.copytree(self.path.parent,second/'resources')
            (second/self.exe.name).touch()
            self.assertEqual(len(patcher.find_antigravity_asars()),2)
            self.assertIsNone(patcher.resolve_asar_path(str(self.root)))
            self.assertEqual(patcher.resolve_asar_path(str(self.exe)),self.path)
            with patch('patcher.restore_asar') as restore,patch('builtins.print'):
                self.assertEqual(patcher.main(['restore']),1)
                restore.assert_not_called()
