# -*- coding: utf-8 -*-
"""生成 1 份「队员 clone 与开工指引」docx（新手级逐步说明，人手一份）。

复用 build_task_cards.py 的封面 / 字体 / 表格 / 页眉页脚版式，与 4 份任务卡同风格。
依据：CONTRIBUTING.md、README.md、docker-compose.yml、frontend/package.json、
.gitattributes、.gitignore，以及本机实测 git remote -v / git status。

用法：python build_clone_guide.py
产物：output/四人任务卡/01_队员Clone与开工指引.docx
不改动：4 份任务卡、索引看板、V1.1 总控、11 份软件工程交付文档。
"""
import os
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "软件开发文档"))

import build_task_cards as tc  # noqa: E402  （顶层仅定义常量与函数，无写文件副作用）
from build_docx import (  # noqa: E402
    ACCENT, BODY_FONT, HEAD_FONT, ASCII_HEAD, ASCII_FONT,
    set_run_font, add_field,
)

PROJECT = tc.PROJECT
UNIT = tc.UNIT
DOC_NO = "DAS-TC-CLONE"
VERSION = "V1.0"
DATE = "2026-11-24"
SECRET = "内部公开"
REPO_WEB = "https://github.com/dawn-031415/urban-uav-airshow-airspace-management"
REPO_HTTPS = REPO_WEB + ".git"
REPO_SSH = "git@github.com:dawn-031415/urban-uav-airshow-airspace-management.git"
CLONE_DIR = "urban-uav-airshow-airspace-management"

setup = tc.setup
header_footer = tc.header_footer
h = tc.h
para = tc.para
label = tc.label
grid = tc.grid
code = tc.code


def steps(doc, rows, *, size=8.4, widths=None):
    """逐步操作表：# | 命令或动作 | 预期输出与判断 | 失败排查。"""
    grid(doc, [["#", "命令 / 动作", "预期输出与判断", "失败排查"]] +
         [[str(i + 1), *r] for i, r in enumerate(rows)],
         widths=widths or [0.8, 6.4, 5.6, 3.6], size=size)


def note(doc, text, *, kind="提示"):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(5)
    set_run_font(p.add_run(kind + "："), size=10, bold=True, east=HEAD_FONT, color=ACCENT)
    set_run_font(p.add_run(text), size=10, east=BODY_FONT)
    return p


def cmd(doc, lines):
    code(doc, lines)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)


def cover(doc):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run(PROJECT), size=18, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    set_run_font(p.add_run("队员 Clone 与开工指引"), size=27, bold=True,
                 east=HEAD_FONT, ascii_font=ASCII_HEAD, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    set_run_font(p.add_run("GitHub 私有仓库 · 三种认证任选 · 新手级逐步说明"), size=13,
                 bold=True, east=HEAD_FONT, color=ACCENT)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    set_run_font(p.add_run("自包含执行件 · A / B / C / D 四人通用 · 无需先读其他文件"),
                 size=10.5, east=BODY_FONT, color=RGBColor(0x55, 0x55, 0x55))
    for _ in range(2):
        doc.add_paragraph()
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", DOC_NO],
        ["文档名称", "队员 Clone 与开工指引（含环境自检 / 分支 PR / 报错速查 / 任务卡衔接）"],
        ["版本 / 编制日期", f"{VERSION} / {DATE}"],
        ["密级 / 状态", f"{SECRET} / 内部执行，待签署"],
        ["编制单位", UNIT],
        ["适用对象", "4 名队员（A 队长 / B 后端接口 / C 后端规则 / D 前端全端），人手一份"],
        ["前置条件", "已用自己的 GitHub 账号接受 Collaborator 邀请（Write 权限）"],
        ["配套文件", "A_ / B_ / C_ / D_ 任务卡共 4 份 docx（不在 Git 仓库内，向 A 队长索取）"],
        ["事实依据", "CONTRIBUTING.md、README.md、docker-compose.yml、package.json、"
                     ".gitattributes、.gitignore、本机实测 git remote -v"],
    ], size=9.5, fill_first_col=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    set_run_font(p.add_run("— 先按本卡把代码取下来并跑通，再打开自己的任务卡开工 —"),
                 size=9, east=BODY_FONT, color=RGBColor(0x88, 0x88, 0x88))
    doc.add_page_break()


def control_page(doc):
    h(doc, "文档信息与修订记录", 1)
    grid(doc, [
        ["项目", "内容"],
        ["文档编号", DOC_NO],
        ["编制 / 审核", "PM / PM（待签署）"],
        ["版本", f"{VERSION}（首版；与 4 份任务卡的 V1.1 配套使用）"],
        ["编制日期", DATE],
        ["密级", SECRET],
        ["适用范围", "本期队员接入 GitHub 私有仓库；不入库、不并入 11 份软件工程交付文档"],
        ["与总控关系", "本卡只做「接入 + 开工」；任务内容一律以各人任务卡第 4 节为准"],
    ], size=9.5, fill_first_col=True)
    grid(doc, [
        ["版本", "日期", "修订说明", "编制", "审核"],
        [VERSION, DATE,
         "按四项确认口径编写：只写队员侧（邀请已完成）、HTTPS 浏览器 / PAT / SSH 三种认证并列，"
         "覆盖环境自检、分支与 PR、报错速查、任务卡衔接；采用逐步命令 + 预期输出 + 失败排查。",
         "PM", "PM（待签署）"],
    ], size=9)
    para(doc, "使用说明：每个小节都按「命令 → 预期输出 → 失败排查」逐步给全；遇到不确定的输出，"
              "先查第 8 节速查表，仍解决不了在群里 @A 队长，不要自行改公共配置。"
              "做完第 9 节清单并签字后，才算具备开工条件。", indent=False, size=10)
    doc.add_page_break()


# ---------------------------------------------------------------- 1 总览

def sec1(doc):
    h(doc, "1　这份卡解决什么（开工前 2 分钟读完）", 1)
    para(doc, "本卡只负责一件事：让你从一台干净的开发机，把这个私有仓库的代码取下来、"
              "认证通过、本地跑起来、建好自己的分支，然后准确接上你那份任务卡。"
              "具体写什么代码、跑哪些验收、什么时候交付，都不在本卡里。", indent=False)
    h(doc, "1.1　覆盖与不覆盖", 2)
    grid(doc, [
        ["本卡覆盖", "本卡不覆盖（去哪里找）"],
        ["装工具 / 配 Git 身份 / 三种认证方式 / clone / 版本自检",
         "邀请协作者、设置分支保护（仓库所有者已做完，见 CONTRIBUTING.md 第 1 节）"],
        ["Docker 起后端、Vite 起前端、演示账号登录、冒烟命令",
         "227 项全量验收与 12 条门禁（各人任务卡第 5、6 节）"],
        ["建分支 / 提交 / push / 开 PR / 冲突处理 / 提交红线",
         "本期 40 个任务块、阶段闸门、交付包（各人任务卡第 4、6、8 节）"],
        ["常见报错速查、与 4 份任务卡的交接指令",
         "业务红线全文（各人任务卡第 3.3 节、README「开发约定」）"],
    ], widths=[8.2, 8.2], size=9)

    h(doc, "1.2　六步路线图（按顺序做，不要跳步）", 2)
    grid(doc, [
        ["步", "做什么", "做完的标志", "本卡章节"],
        ["1", "装 Git / Docker Desktop / Node.js，配好提交身份",
         "四条版本命令都有输出，Node ≥ 20.19", "第 2 节"],
        ["2", "从三种认证里选一种并完成配置", "能用自己的账号通过 GitHub 认证", "第 3 节"],
        ["3", "clone 仓库，做版本自检与换行符自检", "代码齐全且 main 是最新基线", "第 4 节"],
        ["4", "起容器、灌演示数据、起前端、登录", "5173 能登录，8000 能拿 token", "第 5 节"],
        ["5", "从 main 建自己的 feature 分支并推一次", "远端能看到你的分支", "第 6 节"],
        ["6", "向 A 队长索取任务卡 docx，打开对应章节开工", "知道自己第一条任务命令是什么", "第 7 节"],
    ], widths=[0.9, 6.6, 6.0, 2.9], size=9)

    h(doc, "1.3　三条开工前提（任一不满足，先停）", 2)
    note(doc, "你已用自己的 GitHub 账号在邮件或 GitHub 通知里点了 Accept invitation，"
              "权限是 Collaborator / Write。私有仓库对未受邀账号一律显示 Repository not found，"
              "这不是网络问题；不要借用队长或别人的账号登录。", kind="前提 1")
    note(doc, "远端 main 必须是最新基线。第 4 节有版本自检：把 git log -1 的提交号与 A 队长"
              "在群里公布的基线提交号比对，并检查双门户相关文件是否都在。不通过就停下来 @A 队长，"
              "等其同步后重新 git pull --rebase origin main；不要自己补文件、不要从聊天记录拷代码。",
         kind="前提 2")
    note(doc, "任务卡、界面截图、软件工程 docx、交付压缩包都在 output/ 下，而 .gitignore 已排除"
              " /output/，clone 后这些目录根本不存在。4 份任务卡 docx 要向 A 队长单独索取，"
              "拿到后放本机任意位置（建议自建 output/四人任务卡/），不要试图 git add。", kind="前提 3")

    h(doc, "1.4　目录名不一样，别照抄绝对路径", 2)
    para(doc, f"队长本机的工作目录叫 drone-airspace-system，而仓库名是 {CLONE_DIR}；"
              f"clone 下来后你本地的文件夹叫 {CLONE_DIR}。本卡所有命令都在这个新目录里执行，"
              "凡看到带 C:/Users/... 或 /home/... 的绝对路径示例，一律换成你自己 clone 出来的路径。",
         indent=False)
    grid(doc, [
        ["项", "值", "说明"],
        ["仓库网页", REPO_WEB, "Private；需受邀才能看到"],
        ["默认分支", "main", "不要直接在 main 上改代码"],
        ["clone 后目录", CLONE_DIR, "与队长本机目录名不同"],
        ["前端入口", "index.html（内部）/ applicant.html（申请者）", "两个独立 Vite 入口"],
    ], widths=[3.0, 7.6, 5.8], size=9, fill_first_col=True)


# ---------------------------------------------------------------- 2 工具

def sec2(doc):
    h(doc, "2　第 1 步：装工具、配 Git 身份", 1)
    para(doc, "Windows 建议统一用 Git Bash（在文件夹空白处右键 Git Bash Here）；"
              "macOS / Linux 用系统终端。下表四列分别是「做什么 / 命令 / 看到什么才算成功 / 出错怎么办」。",
         indent=False)
    steps(doc, [
        ["检查 Git：git --version",
         "git version 2.4x.x（≥ 2.30 即可）",
         "未安装：Windows 装 Git for Windows，安装时勾选 Git Bash 与 Git Credential Manager；"
         "macOS 用 xcode-select --install 或 brew install git"],
        ["检查 Docker：docker --version，并启动 Docker Desktop",
         "Docker version 2x.x；托盘鲸鱼图标为 Running；docker info 不报 cannot connect",
         "未装 Docker Desktop 先装并重启；Windows 需启用 WSL2 后端；公司机器注意代理与杀软拦截"],
        ["检查 Node：node -v",
         "v20.19.x 或更高（v22 亦可）",
         "package.json 的 engines 是 >=20.19，Vite 7 要求；CONTRIBUTING.md 里写的 18+ 已过时，"
         "18 / 19 会报 EBADENGINE 或 Vite 启动失败，请升级 Node"],
        ["检查 npm：npm -v",
         "10.x 或更高，随 Node 一起装好",
         "报 'npm' 不是内部命令 → Node 未加入 PATH，重装并勾选 Add to PATH"],
        ["配置提交身份（在 clone 后的仓库目录内执行）：\n"
         "git config user.name \"你的名字\"\n"
         "git config user.email \"你的GitHub绑定邮箱\"",
         "两条命令无输出；git config user.name 能回显你填的名字",
         "邮箱建议与 GitHub 账号绑定邮箱一致，否则 commit 不计入你的贡献；"
         "不要用队长的名字；不加 --global 只影响本仓库"],
        ["换行符检查：git config --get core.autocrlf",
         "Windows 常见 true，macOS 常见 input 或空，都不用改",
         ".gitattributes 已强制 *.bat 用 CRLF、*.sh 用 LF；不要手工转编码、不要改 start-*.bat"],
    ], size=8.3)
    note(doc, "Git 2.30+ 才会自带 Git Credential Manager，走第 3 节方式 A 时省很多事；"
              "若你的 Git 太旧，建议先升级再往下做。")
    h(doc, "2.1　Windows / macOS 差异一句话", 2)
    grid(doc, [
        ["事项", "Windows", "macOS / Linux"],
        ["终端", "Git Bash（也可用 PowerShell，但含 $() 的示例请用 Git Bash）", "系统终端 / zsh"],
        ["一键脚本", "可双击 start-db.bat、start-frontend.bat", "没有 .bat，直接照第 5 节敲命令"],
        ["后端命令", "一律 docker compose exec -T backend ...（本机缺 GDAL）", "同样走容器，保持口径一致"],
        ["凭据存放", "Windows 凭据管理器（Git Credential Manager）", "钥匙串 osxkeychain / libsecret"],
    ], widths=[2.6, 7.2, 6.6], size=9)


# ---------------------------------------------------------------- 3 认证

def sec3(doc):
    h(doc, "3　第 2 步：三种认证任选一种", 1)
    para(doc, "私有仓库必须先认证再 clone。**GitHub 已不支持用账号密码直接做 HTTPS Git 认证**："
              "密码栏必须填 PAT，或改用浏览器授权，或走 SSH。三种方式结果等价，选一种做到底即可，"
              "不要三种混着配。", indent=False)
    grid(doc, [
        ["方式", "适合谁", "clone 地址", "凭据存在哪", "典型报错"],
        ["A · HTTPS + 浏览器登录（推荐）", "Windows / macOS 有图形界面、想少配置",
         REPO_HTTPS, "Git Credential Manager → 系统凭据管理器 / 钥匙串",
         "弹窗不出现、登错账号"],
        ["B · HTTPS + PAT 令牌", "无浏览器、公司网络挡弹窗、要脚本化",
         REPO_HTTPS + "（密码填 token）", "凭据管理器；绝不写进 URL 或代码",
         "Authentication failed / 403"],
        ["C · SSH Key", "本来就用 SSH、想长期免密",
         REPO_SSH, "~/.ssh/id_ed25519 + ssh-agent",
         "Permission denied (publickey)"],
    ], widths=[3.4, 3.4, 3.8, 3.2, 2.6], size=8.2)
    note(doc, "安全红线：只用自己的 GitHub 账号；不共用队长账号；PAT 只显示一次，生成后立刻存好；"
              "token 不要写进 clone URL、命令行历史、代码或 .env；仓库保持 Private，不要改成 Public。",
         kind="红线")

    h(doc, "3.1　方式 A · HTTPS + 浏览器登录（最省事）", 2)
    steps(doc, [
        ["检查凭据助手：git config --show-origin --get credential.helper",
         "输出 manager（Windows）或 osxkeychain（macOS）等，说明已启用",
         "空输出：执行 git config --global credential.helper manager（macOS 可用 osxkeychain）"],
        ["执行第 4 节的 git clone https://... 命令",
         "首次自动弹出浏览器 / 设备登录页，要求用 GitHub 账号授权",
         "不弹窗：确认 Git ≥2.30 且装了 GCM；或改走方式 B / C"],
        ["在浏览器里登录**你自己**那个已受邀的 GitHub 账号，点 Authorize",
         "页面显示 Authentication successful，终端继续下载",
         "登了别的账号 → 报 Repository not found；清除凭据后重来（见下）"],
        ["终端出现 Cloning into ... / done.，本方式完成",
         "本地出现 " + CLONE_DIR + " 目录",
         "若卡在 403：确认邀请已接受且权限为 Write"],
    ], size=8.4)
    cmd(doc, ["# 清掉登错的凭据后重来（Git Bash / macOS 均可）",
              "printf \"protocol=https\\nhost=github.com\\n\\n\" | git credential reject"])
    note(doc, "Windows 也可走「控制面板 → 凭据管理器 → Windows 凭据 → git:https://github.com → 删除」，"
              "下次 clone 会重新弹授权。", kind="补充")

    h(doc, "3.2　方式 B · HTTPS + PAT 令牌", 2)
    steps(doc, [
        ["打开 GitHub → 右上角头像 → Settings → Developer settings → "
         "Personal access tokens → Fine-grained tokens → Generate new token",
         "进入新建令牌表单",
         "找不到菜单：确认登录的是自己账号；组织策略可能限制 token，找 A 队长"],
        ["Token name 填 drone-airspace-dev；Expiration 选 90 days；"
         "Resource owner 选仓库所有者；Repository access 选 Only select repositories 并勾选本仓库",
         "只选中 " + CLONE_DIR + " 这一个仓库",
         "不要选 All repositories；权限范围越小越安全"],
        ["Permissions → Repository permissions：Contents = Read and Write、"
         "Metadata = Read（必选）；需要 API 提 PR 再加 Pull requests = Read and Write",
         "Contents 读写、Metadata 只读已勾上",
         "只给 Read 会导致 push 报 Permission denied；回来改权限或重发 token"],
        ["点 Generate token，**立刻复制** github_pat_ 开头的字符串（只显示一次）",
         "令牌已存到本机密码管理器，不贴群、不写文件",
         "忘了复制只能重新生成；旧 token 记得 Revoke"],
        ["执行第 4 节的 git clone https://... 命令；用户名填你的 GitHub 用户名，"
         "**密码栏粘贴 token**（不是账号密码）",
         "Cloning into ... / done.；凭据被 GCM 记住，后续 push 不再问",
         "Authentication failed：先执行下方 credential reject 清旧密码，再重试"],
        ["验证：git remote -v 指向 https://github.com/...",
         "地址里**不含** token 字符串",
         "若含 token：立即 git remote set-url origin " + REPO_HTTPS + " 并轮换该 token"],
    ], size=8.2)
    note(doc, "不要把 token 拼进 URL（例如 https://TOKEN@github.com/...），那会留在 shell 历史、"
              "进程列表和 .git/config 里；正确做法是让 clone 提示输入，由凭据管理器保存。",
         kind="红线")

    h(doc, "3.3　方式 C · SSH Key", 2)
    steps(doc, [
        ["生成密钥：ssh-keygen -t ed25519 -C \"你的GitHub绑定邮箱\"（一路回车）",
         "~/.ssh/ 下出现 id_ed25519 与 id_ed25519.pub",
         "已有密钥可直接复用，不要覆盖；Windows 无 ssh-keygen 时安装 OpenSSH 客户端"],
        ["复制公钥：cat ~/.ssh/id_ed25519.pub（Windows 也可用 type 或记事本打开）",
         "得到以 ssh-ed25519 开头、邮箱结尾的一整行",
         "只复制 .pub 公钥；私钥 id_ed25519 绝不外发"],
        ["GitHub → Settings → SSH and GPG keys → New SSH key → 粘贴 → Add SSH key",
         "列表里出现一条新 key",
         "报 Key is invalid：检查是否复制了换行或漏了头部"],
        ["测试：ssh -T git@github.com（首次输入 yes 确认指纹）",
         "Hi <你的用户名>! You've successfully authenticated...",
         "Permission denied (publickey)：确认 ssh-agent 已加载密钥，见下方命令"],
        ["用 SSH 地址 clone（第 4 节命令替换成 git@github.com:... 那条）",
         "Cloning into ... / done.；git remote -v 显示 git@github.com",
         "仍走 HTTPS 说明地址没换，用 git remote set-url origin 改"],
    ], size=8.3)
    cmd(doc, ["# SSH 认证失败时（Git Bash / macOS）",
              "eval \"$(ssh-agent -s)\"",
              "ssh-add ~/.ssh/id_ed25519",
              "ssh -T git@github.com"])

    h(doc, "3.4　做到一半想换方式", 2)
    para(doc, "不用重新 clone。在项目根目录执行 git remote set-url origin <新地址>，"
              "再用 git remote -v 确认即可；HTTPS 与 SSH 的地址分别为：", indent=False)
    cmd(doc, ["# 换成 SSH",
              "git remote set-url origin " + REPO_SSH,
              "# 换回 HTTPS",
              "git remote set-url origin " + REPO_HTTPS,
              "git remote -v"])


# ---------------------------------------------------------------- 4 clone

def sec4(doc):
    h(doc, "4　第 3 步：clone 并确认拿到的是最新代码", 1)
    para(doc, "先挑一个放代码的父目录（路径不要有中文和空格），cd 进去，再执行下面任一条：",
         indent=False)
    cmd(doc, ["# 方式 A / B：HTTPS（推荐）",
              "git clone " + REPO_HTTPS,
              "# 方式 C：SSH",
              "# git clone " + REPO_SSH,
              "cd " + CLONE_DIR])
    steps(doc, [
        ["git remote -v",
         "origin 两条都指向 dawn-031415/" + CLONE_DIR,
         "指到别处：git remote set-url origin 修正；多个 remote 先问 A 队长"],
        ["git branch --show-current",
         "main",
         "不是 main：git switch main；不要删库重来"],
        ["git log -1 --oneline",
         "一条提交号 + 说明；与 A 队长在群里公布的**基线提交号**一致",
         "不一致：先 git pull --rebase origin main，再比对；仍不一致 → 停下来 @A 队长"],
        ["版本自检：ls frontend/applicant.html frontend/src/roles.js "
         "frontend/scripts/verify-portals.mjs",
         "三个文件路径都被列出来，无 No such file",
         "缺任一文件说明远端 main 尚未同步最新代码（双门户与验收脚本未入库）；"
         "**停止开工**，@A 队长，等同步后重新 pull 并自检"],
        ["换行自检：git ls-files --eol start-db.bat start-frontend.bat",
         "两行都含 w/crlf（工作区是 CRLF）",
         "出现 w/lf：git checkout -- start-db.bat start-frontend.bat；仍不行重新 clone"],
        ["干净度自检：git status --short",
         "无输出（工作区干净）",
         "有 ?? 或 M 说明你动过文件；先确认不是自己改的，别急着 add"],
        ["目录速览：ls",
         "backend/ frontend/ docker-compose.yml start-db.bat start-frontend.bat "
         "CONTRIBUTING.md README.md；**没有 output/**",
         "看到 output/ 是本地自建的，属正常；里面的东西永远不要 git add"],
    ], size=8.2)
    note(doc, "版本自检是硬门槛。若自检不通过，说明远端 main 不是最新基线（历史上曾出现双门户、"
              "角色分流、verify:portals / verify:approval 等改动尚未入库的情况），任务卡第 4 节里"
              "提到的文件和命令会找不到。正确动作只有一个：在群里 @A 队长，等其同步后 "
              "git pull --rebase origin main 再自检；不要自己新建同名文件、"
              "不要从压缩包或聊天记录里拷代码进去。", kind="最重要")
    note(doc, "Windows 下若看到 warning: LF will be replaced by CRLF，属 .gitattributes 的预期行为，"
              "不是错误；只有 .bat 必须保持 CRLF + 纯 ASCII，不要加 chcp 65001、不要写中文提示。",
         kind="补充")


# ---------------------------------------------------------------- 5 环境

def sec5(doc):
    h(doc, "5　第 4 步：本地跑起来并登录（环境自检）", 1)
    para(doc, "以下命令一律在 clone 出来的项目根目录执行；后端命令一律走容器，"
              "Windows 本机直接跑 manage.py 会因缺少 GDAL / GEOS / PROJ 失败。"
              "首次 docker compose up -d 会构建镜像，国内网络已配好镜像代理与国内源，可能需要几分钟。",
         indent=False)
    steps(doc, [
        ["确认 Docker Desktop 已启动（托盘 Running）",
         "docker info 正常输出，不报 cannot connect to the Docker daemon",
         "先启动 Docker Desktop 再继续；WSL2 未启用按提示修复"],
        ["docker compose up -d",
         "drone_postgis 与 drone_backend 两个容器创建 / Started",
         "端口 5432 / 8000 被占用：docker compose ps 与 netstat -ano | findstr :8000 查占用的进程；"
         "国内已用 docker.1ms.run 代理，海外环境删 docker-compose.yml 里三个 build args"],
        ["docker compose ps",
         "postgis 为 Up (healthy)、backend 为 Up",
         "backend 反复重启：docker compose logs backend 看报错，多为 DB 未就绪"],
        ["docker compose exec -T backend python manage.py migrate --check",
         "无输出、退出码 0，表示迁移齐全",
         "提示有未应用迁移：先 docker compose exec -T backend python manage.py migrate"],
        ["docker compose exec -T backend python manage.py migrate",
         "Applying ... OK 一串，无 Traceback",
         "报 GDAL 找不到：说明在 Windows 本机跑了，必须加 docker compose exec -T backend 前缀"],
        ["docker compose exec -T backend python manage.py seed_demo",
         "导入 3 个空域 + 3 个禁飞区 + 4 个演示账号，无 Traceback",
         "重复执行安全（update_or_create）；账号是 seed 生成的，clone 下来不会自带"],
        ["docker compose exec -T backend python manage.py seed_reference",
         "导入规则 / 地形 / 材料 / 六级空域 / 通知，默认不生成申请单",
         "不加 --with-applications，避免干扰 C-01~C-08 冲突验收"],
        ["cd frontend && npm install",
         "node_modules/ 生成，无 EBADENGINE、无 ERESOLVE",
         "EBADENGINE → Node 版本低于 20.19，升级；网络慢可换 npm 镜像源"],
        ["（可选）cp .env.example .env.local",
         "文件存在且保持占位符；未填高德 Key 会自动降级为无底图坐标画板",
         "降级是正常行为，绘制→提交→回读链路仍可用；有效 Key 只放 .env.local，永不入库"],
        ["npm run dev（另开一个终端，留在 frontend 目录）",
         "终端出现 Local: http://127.0.0.1:5173/",
         "不要双击 frontend/index.html 用 file:// 打开；必须走 Vite dev server"],
        ["浏览器打开 http://127.0.0.1:5173/ ，用 reviewer01 / rev123456 登录",
         "进入运行概览，顶栏可见四个导航（运行概览 / 区域登记 / 审批中心 / 指挥中心）",
         "登录无响应多为后端未起或 8000 未通；申请者门户请用 /applicant.html + applicant01"],
        ["后端连通自检：curl -s -X POST http://127.0.0.1:8000/api/auth/token/ "
         "-H \"Content-Type: application/json\" "
         "-d '{\"username\":\"reviewer01\",\"password\":\"rev123456\"}'",
         "返回一段 JSON，含 access 与 refresh 字段",
         "连接被拒 → 后端容器未起；401 → 确认 seed_demo 已跑、账号密码无拼写错误"],
    ], size=8.0)

    h(doc, "5.1　Windows 一键脚本（等价替代）", 2)
    para(doc, "不想敲上面第 2 / 10 步，可在项目根目录双击 start-db.bat 起容器，"
              "再双击 start-frontend.bat 起前端（它会自动 npm install 并 npm start 打开浏览器）。"
              "这两个脚本必须保持纯 ASCII + CRLF；若报 'ho' is not recognized 或 "
              "ENOENT ... package.json，用 git checkout -- start-db.bat start-frontend.bat 还原。",
         indent=False)

    h(doc, "5.2　三条冒烟命令（确认代码没坏，不是全量验收）", 2)
    cmd(doc, ["# 在 frontend 目录（纯函数单测，不需要后端）",
              "npm test",
              "npm run build",
              "# 在 backend 容器（模型层验收，14 项）",
              "docker compose exec -T backend python manage.py verify_demo"])
    para(doc, "三条都通过即可开工。**不要在接入阶段跑全量 227 项**："
              "12 条门禁、verify:console / verify:portals / verify:approval 等需要后端与浏览器环境，"
              "按各人任务卡第 5 节在对应阶段执行。", indent=False)
    note(doc, "若你是 D，npm test / npm run build 与任务卡 T-D01 重复，跑一次即可，"
              "把输出直接回填 T-D01 的「执行结果」栏，不必跑两遍。", kind="衔接")
    grid(doc, [
        ["用途", "地址 / 账号", "备注"],
        ["内部工作台", "http://127.0.0.1:5173/", "reviewer01 / rev123456 或 admin01 / adm123456"],
        ["申请者门户", "http://127.0.0.1:5173/applicant.html", "applicant01 / app123456；org01 / org123456"],
        ["Django 后台", "http://localhost:8000/admin/", "admin01 / adm123456"],
        ["API 根", "http://localhost:8000/api/", "除登录 / 刷新外需 Bearer token"],
        ["数据库", "localhost:5432 / work_db / gaussdb / dev_pass", "DBeaver 可选，不作为准出条件"],
    ], widths=[3.0, 6.4, 7.0], size=9)


# ---------------------------------------------------------------- 6 协作

def sec6(doc):
    h(doc, "6　第 5 步：分支 / 提交 / PR", 1)
    para(doc, "仓库协作口径见根目录 CONTRIBUTING.md 第 4 节：从 main 开 feature 分支 → "
              "push → 网页提 PR → A 队长 Review 后 Squash and merge。每次动手前先同步主干。",
         indent=False)
    cmd(doc, ["# 1. 每次开工先同步（不要跳过）",
              "git switch main",
              "git pull --rebase origin main",
              "",
              "# 2. 从 main 开自己的分支，代号用 A / B / C / D",
              "git switch -c feature/<你的代号>-简述",
              "# 例：feature/B-r04-admin、feature/C-conflict-tests、feature/D-applicant-form",
              "",
              "# 3. 改代码、自测，然后提交",
              "git status",
              "git add -A",
              "git commit -m \"feat: 一句话说明改了什么\"",
              "",
              "# 4. 推自己的分支（首次用 -u 建立跟踪）",
              "git push -u origin feature/<你的代号>-简述"])
    steps(doc, [
        ["每次开工：git switch main && git pull --rebase origin main",
         "Already up to date，或列出新提交",
         "有本地未提交改动先 commit 或 stash，再 pull"],
        ["git switch -c feature/<代号>-简述",
         "Switched to a new branch 'feature/...'",
         "禁止直接在 main 上改；分支名别用中文和空格"],
        ["git status → git add -A → git commit -m \"类型: 说明\"",
         "git status 显示 working tree clean；git log -1 能看到自己的提交",
         "提交前缀用 feat / fix / docs / test / refactor / chore；一次提交只做一件事"],
        ["git push -u origin feature/<代号>-简述",
         "远端出现同名分支，终端给出 Compare & pull request 链接",
         "! [rejected] (fetch first)：先 git pull --rebase origin main 再推；绝不对 main 强推"],
        ["网页打开 PR → 填改动说明 + 自测 / 验收结果 → Create pull request",
         "PR 页面列出你的提交与 diff",
         "diff 里出现 node_modules / dist / output / .env.local 说明误提交了，先清理再提"],
        ["A 队长 Review → Squash and merge → 合并后本地清理（见下方命令）",
         "main 上出现合并提交；本地分支可删",
         "有冲突按下方 rebase 流程处理，不要直接改 main"],
    ], size=8.4)
    cmd(doc, ["# 合并后清理本地",
              "git switch main && git pull --rebase origin main",
              "git branch -d feature/<你的代号>-简述",
              "git fetch --prune origin",
              "",
              "# 自己的分支落后于 main、或 PR 提示冲突时",
              "git fetch origin",
              "git rebase origin/main",
              "# 按提示解决冲突 → git add <文件> → git rebase --continue",
              "git push --force-with-lease origin feature/<你的代号>-简述"])

    h(doc, "6.1　提交红线（照抄 CONTRIBUTING.md 第 5 节）", 2)
    grid(doc, [
        ["红线", "具体做法"],
        ["这些绝不入库", "node_modules/、dist/、.venv/、__pycache__/、db.sqlite3、backend/media/、"
                        "output/、.workbuddy/、任何 .env.local 或有效密钥（.gitignore 已排除，"
                        "但别用 git add -f 强行加）"],
        ["模型改动必带迁移", "改了 */models.py 就把对应的 */migrations/*.py 一起提交，"
                             "否则队友 migrate 后字段不一致"],
        ["启动脚本别动编码", "start-db.bat / start-frontend.bat 保持纯 ASCII + CRLF，"
                            "不要加 chcp 65001，不要写中文提示"],
        ["不要强推 main", "--force-with-lease 只允许用在自己未合并的 feature 分支；"
                          "绝不对 main 使用任何强制推送"],
        ["业务红线先读", "README「开发约定」与各人任务卡第 3.3 节：全库 WGS84、"
                        "状态只经 transition() 变更、合规真源 compliance/rules.py、PANEL_IDS 显式映射"],
    ], widths=[3.6, 12.8], size=9, fill_first_col=True)
    note(doc, "任务卡第 2 节的第 2~3 步（pull + 建分支）与本节第 1~2 步是同一件事，"
              "做一次即可，不要建两条分支。本卡第 5 节已把容器与前端起过一次，"
              "任务卡第 2 节其余步骤属幂等复核，不必重复整套流程，"
              "直接从第 4 节自己的首个任务块开工即可。", kind="衔接")


# ---------------------------------------------------------------- 7 交接

def sec7(doc):
    h(doc, "7　第 6 步：交接 —— 打开你自己的任务卡", 1)
    note(doc, "4 份任务卡 docx 不在 Git 仓库里（output/ 被 .gitignore 排除），"
              "clone 后不会自动出现。请向 A 队长索取 A_ / B_ / C_ / D_ 任务卡中的**自己那一份**，"
              "以及 00_四人任务索引看板（可选）。拿到后放本机任意位置，不要放进仓库后 git add。",
         kind="前提")
    grid(doc, [
        ["你是", "打开这份文件", "从第几节开始", "第一条要跑的命令", "先向谁拿什么"],
        ["A 队长", "A_队长_任务卡.docx", "第 1 节 → 第 2 节 → 第 4 节 T-A01",
         "mkdir -p output/四人开发",
         "无；由你主持阶段开始 15 min 对齐会，公布基线提交号与闸门记录"],
        ["B 后端接口", "B_后端接口_任务卡.docx", "第 1 节 → 第 2 节 → 第 4 节 T-B01",
         "docker compose exec -T backend python manage.py makemigrations --check --dry-run",
         "无硬性输入；S1 对齐会把模型核对表交 A 填 fr-trace；先读 5 个 app 的 models.py"],
        ["C 后端规则", "C_后端规则_任务卡.docx", "第 1 节 → 第 2 节 → 第 4 节 T-C01",
         "docker compose exec -T backend python manage.py shell -c \"...area__intersects=poly...\"（完整命令见 T-C01 第 1 步）",
         "需运行中的 PostGIS；先读 airspace/models.py 的几何字段"],
        ["D 前端全端", "D_前端全端_任务卡.docx", "第 1 节 → 第 2 节 → 第 4 节 T-D01",
         "cd frontend && npm install",
         "需 Node.js ≥20.19；先确认双入口 index.html / applicant.html 都在"],
    ], widths=[1.8, 3.4, 3.4, 4.2, 3.6], size=8.2)
    h(doc, "7.1　接入完成后的固定顺序", 2)
    grid(doc, [
        ["顺序", "动作", "完成判据"],
        ["1", "本卡第 2~6 步全部打勾并签字（第 9 节）", "能登录 5173、能拿 token、远端有你的分支"],
        ["2", "打开自己任务卡第 2 节，把 10 步环境准备做完", "任务卡第 2 节截图 / 输出摘要已回填"],
        ["3", "按任务卡第 4 节从 S1 的任务块开始，做完一块 push 一次", "每块勾选位与「实际完成日期」已填"],
        ["4", "阶段结束时参加 A 主持的准出闸门会（G1~G5）", "闸门记录写实际日期，不预排日历"],
        ["5", "按任务卡第 5 节跑 12 条门禁，G5 通过后交付", "12 条全绿、交付包 SHA256 可核"],
    ], widths=[1.2, 8.6, 6.6], size=9)
    para(doc, "判断口诀：字段接口状态找 B，判定阈值评分找 C，界面交互截图找 D，对齐文档交付找 A。"
              "本卡只负责「接入」，任何任务口径冲突以各人任务卡与 V1.1 总控为准。", indent=False)


# ---------------------------------------------------------------- 8 报错

def sec8(doc):
    h(doc, "8　常见报错速查（先查这里，再问人）", 1)
    grid(doc, [
        ["现象", "原因", "处理"],
        ["Repository not found / clone 403",
         "未受邀、邀请未接受，或浏览器登了别的 GitHub 账号",
         "确认自己的账号已 Accept invitation（Write）；清除凭据重新认证"],
        ["remote: Permission to ... denied（push 时）",
         "协作者权限是 Read，或 PAT 只给了 Contents: Read",
         "让 A 队长改 Write；PAT 补 Contents: Read and Write 并重新存凭据"],
        ["Authentication failed / Password authentication removed",
         "HTTPS 密码栏填了账号密码",
         "密码栏改填 PAT，或改走浏览器授权 / SSH；不要共用队长账号"],
        ["Permission denied (publickey)",
         "SSH 公钥没加到 GitHub，或 ssh-agent 未加载密钥",
         "ssh -T git@github.com 自测；ssh-add ~/.ssh/id_ed25519；或临时改走 HTTPS"],
        ["基线提交号对不上 / 缺 applicant.html、roles.js",
         "远端 main 尚未同步最新代码",
         "git pull --rebase origin main 后重新自检；仍不对就 @A 队长，不要自己补文件"],
        ["! [rejected] (fetch first)",
         "本地落后于远端 main",
         "git pull --rebase origin main 再 push；绝不对 main 强推"],
        ["PR 显示冲突 / rebase 中断",
         "自己的分支落后于 main",
         "git fetch origin && git rebase origin/main → 解决冲突 → git add → git rebase --continue"],
        ["bat 报 'ho' is not recognized / ENOENT package.json",
         "start-*.bat 被转成 LF 或写入非 ASCII",
         "git checkout -- start-db.bat start-frontend.bat；.gitattributes 会强制 CRLF"],
        ["git status 里出现 output/、.env.local、node_modules/",
         "误把本地产物或依赖加进暂存区",
         "git reset 撤销暂存；确认 .gitignore 规则，不要用 add -f"],
        ["npm install 报 EBADENGINE / Vite 起不来",
         "Node 低于 20.19（CONTRIBUTING 里的 18+ 已过时）",
         "升级 Node.js 20.19+，重装后 npm -v 复查"],
        ["docker: cannot connect to the Docker daemon",
         "Docker Desktop 未启动或 WSL2 未就绪",
         "启动 Docker Desktop 等托盘变绿，docker info 通了再继续"],
        ["端口 5432 / 8000 / 5173 被占用",
         "本机已有数据库 / 后端 / 前端进程",
         "docker compose ps；netstat -ano | findstr :8000 找 PID；停掉旧进程或改端口"],
        ["manage.py 报找不到 GDAL / GEOS / PROJ",
         "在 Windows 本机直接跑了后端命令",
         "一律加前缀 docker compose exec -T backend python manage.py ..."],
        ["前端无样式、登录按钮无响应",
         "用 file:// 双击打开了 frontend/index.html",
         "关掉该页，在 frontend 目录执行 npm run dev，访问 127.0.0.1:5173"],
        ["登录 401 / 账号不存在",
         "seed_demo 未执行，或用了未生成的账号",
         "docker compose exec -T backend python manage.py seed_demo；再用 README 账号表登录"],
        ["地图一片空白",
         "未配置高德 Key 或加载失败",
         "正常降级为无底图坐标画板，绘制→提交→回读照常可用，不是故障"],
        ["USERKEY_PLAT_NOMATCH",
         "高德 Key 类型选错（选成了 Web 服务）",
         "必须申请「Web 端 JS API」Key，且与 32 位 jscode 配对，只存 .env.local"],
        ["提交申请返回 409",
         "命中阻断级冲突（如 C-01 禁飞区）",
         "正常行为，读响应 detail 里的 C-xx 明细，申请保持草稿"],
    ], widths=[4.4, 5.0, 7.0], size=8.2)
    para(doc, "仍解决不了：把「命令原文 + 完整报错 + 你走到第几步」发到群里 @A 队长，"
              "记入 output/四人开发/联调问题清单.md（该文件也不入库），"
              "不要自己硬改公共配置或绕过认证。", indent=False, size=10)


# ---------------------------------------------------------------- 9 清单

def sec9(doc):
    h(doc, "9　完成清单（逐行勾选，签完字才算能开工）", 1)
    grid(doc, [
        ["□", "#", "完成判据", "实际完成日期", "结果 / 备注"],
        ["□", "1", "Git / Docker / Node ≥20.19 / npm 四条版本命令均有输出", "", ""],
        ["□", "2", "git config user.name / user.email 配成自己的 GitHub 身份", "", ""],
        ["□", "3", "三种认证里选定一种，并能通过 GitHub 认证", "", ""],
        ["□", "4", "clone 成功，git remote -v 与分支 main 均正确", "", ""],
        ["□", "5", "版本自检通过：基线提交号一致 + 三个双门户文件都在", "", ""],
        ["□", "6", "git ls-files --eol 显示两个 .bat 为 w/crlf", "", ""],
        ["□", "7", "docker compose up -d 后两个容器 Up，migrate / seed 均无报错", "", ""],
        ["□", "8", "npm install 通过，Vite 在 5173 起来，reviewer01 能登录", "", ""],
        ["□", "9", "登录接口能返回 access，npm test / npm run build 冒烟通过", "", ""],
        ["□", "10", "从 main 建好自己的 feature 分支并 push 成功", "", ""],
        ["□", "11", "已从 A 队长处拿到自己那份任务卡 docx", "", ""],
        ["□", "12", "已确认任务卡第 2 节第 2~3 步与本卡第 6 节不重复执行", "", ""],
    ], widths=[0.8, 0.8, 8.6, 2.8, 3.4], size=9)
    label(doc, "本人签字：", "________________　　日期：____________")
    label(doc, "A 队长确认：", "________________　　日期：____________（确认基线提交号已对齐）")
    h(doc, "附录 A　一页速查卡", 1)
    grid(doc, [
        ["项", "值"],
        ["仓库（Private）", REPO_WEB],
        ["HTTPS clone", REPO_HTTPS],
        ["SSH clone", REPO_SSH],
        ["默认分支 / 分支命名", "main / feature/<代号>-简述（A、B、C、D）"],
        ["clone 后目录", CLONE_DIR],
        ["前端 / 申请者门户 / 后台 / API", "127.0.0.1:5173/ ｜ /applicant.html ｜ "
                                          "localhost:8000/admin/ ｜ localhost:8000/api/"],
        ["演示账号", "applicant01/app123456、org01/org123456、"
                     "reviewer01/rev123456、admin01/adm123456"],
        ["数据库", "localhost:5432 / work_db / gaussdb / dev_pass"],
        ["后端命令前缀", "docker compose exec -T backend python manage.py ..."],
        ["绝不入库", "output/、.workbuddy/、.env.local、node_modules/、dist/、有效密钥"],
        ["配套文件", "A/B/C/D 任务卡 4 份 docx + 00 索引看板（向 A 队长索取）"],
    ], widths=[4.4, 12.0], size=9, fill_first_col=True)
    h(doc, "附录 B　术语与口径", 1)
    grid(doc, [
        ["术语", "含义"],
        ["Collaborator (Write)", "私有仓库协作者写权限：能 clone、建分支、push、提 PR；不需要 Admin"],
        ["GCM", "Git Credential Manager，弹浏览器做 GitHub OAuth 并把凭据存进系统凭据管理器"],
        ["PAT (fine-grained)", "细粒度个人访问令牌；本仓库只勾 Contents 读写 + Metadata 只读"],
        ["基线提交号", "A 队长在群里公布的最新 main 提交短哈希，用来判断你 clone 的是否最新版"],
        ["feature 分支", "从 main 开出、只属于你的改动分支；合并后删除"],
        ["Squash and merge", "PR 合并方式：把多条提交压成一条进 main，由 A 队长执行"],
        ["双门户", "index.html 内部工作台 + applicant.html 申请者门户，两个独立 Vite 入口"],
        ["阶段 / 闸门", "S1~S5 与 G1~G5；不固定工期，靠闸门推进，不靠日历"],
        ["DoD", "完成判据；任务卡每个任务块末尾都有，没达到就不算做完"],
    ], widths=[4.4, 12.0], size=9, fill_first_col=True)
    para(doc, "本卡为自包含执行件，依据 CONTRIBUTING.md、README.md 与本机实测配置编写；"
              "口径冲突时以仓库内 CONTRIBUTING.md / README.md 与各人任务卡为准。"
              "本卡不入库、不改写 11 份软件工程交付文档。", indent=False, size=9.5)


def main():
    doc = Document()
    sec = setup(doc)
    header_footer(sec, f"队员 Clone 与开工指引 · {DOC_NO}")
    cover(doc)
    control_page(doc)
    sec1(doc)
    sec2(doc)
    sec3(doc)
    sec4(doc)
    sec5(doc)
    sec6(doc)
    sec7(doc)
    sec8(doc)
    sec9(doc)
    out = os.path.join(ROOT, "01_队员Clone与开工指引.docx")
    doc.save(out)

    # 自检：可重新打开、章节齐全、勾选位与关键事实齐全
    from docx import Document as D
    d = D(out)
    text = "\n".join(p.text for p in d.paragraphs)
    text += "\n" + "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
    must = ["第 1 步", "第 2 步", "第 3 步", "第 4 步", "第 5 步", "第 6 步",
            "方式 A", "方式 B", "方式 C", REPO_HTTPS, REPO_SSH,
            "20.19", "applicant.html", "基线提交号", "output/", "feature/",
            "常见报错速查", "完成清单", "本人签字", "Squash and merge",
            "git pull --rebase origin main", "ssh -T git@github.com"]
    missing = [x for x in must if x not in text]
    assert not missing, f"缺少关键内容: {missing}"
    print(f"{os.path.basename(out)}: 段落 {len(d.paragraphs)}, 表格 {len(d.tables)}, "
          f"字符 {len(text)}, 勾选位 {text.count('□')}, 页码字段已写入")
    print("生成完毕：", out)


if __name__ == "__main__":
    main()
