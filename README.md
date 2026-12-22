# 拾光小家

一个可以在家庭局域网运行的共享相册、影视库和文件空间。手机、平板和电脑用浏览器打开同一个地址，全家共用媒体和收藏，管理员负责文件整理与权限设置。支持多文件上传、拖放、按名称搜索、分类、网格和列表、排序、全屏看图、视频进度跳转与原件下载。所有资源均在本机提供，运行时无需外网或第三方账号。

## 安卓客户端

[下载拾光小家 1.1 APK](frontend/static/home-space.apk) · [安装和构建说明](android/README.md)

使用 Android 8.0 或以上版本并更新系统 WebView。也可以在更新后的家庭网站上用安卓浏览器点右上角头像，选择「下载安卓客户端」。客户端固定连接 `http://192.168.31.58:2000`，只需输入家庭访问密码（`HOME_PASSWORD`），未设置可留空。客户端沿用网站的相册、影视、文件、收藏和管理功能，上传与下载使用系统文件选择器。只在可信内网使用 HTTP。

## 浏览家庭空间

- 首页展示当天日期和最近添加的内容。切换到分类或搜索后，页面直接显示结果。点右上角猫咪头像可查看分类数量、跳转到分类或进入管理后台。
- 照片可全屏查看，在手机上左右轻扫切换，电脑上可用方向键。选择上传文件前，可展开「支持的格式与大小」查看限制。
- 首页插画随项目提供。品牌名和欢迎语使用 Ma Shan Zheng 字体的本地子集，许可见 [SIL OFL 1.1](frontend/static/MaShanZheng-OFL.txt)。其余文字使用系统字体。

## 家庭文件

打开「电视剧」和「收藏」之间的「文件」，点「新建文件夹」，例如「家庭资料」。选中文件夹后点「上传」，可一次选择多个文件，也可拖放上传。上传窗口里也能选择或新建文件夹。文件夹支持一级分类，未指定文件夹的内容归入「未分类」。

- 支持任意格式，包括无扩展名文件和空文件。单个文件仍受 `HOME_MAX_MB` 限制。通过这里上传的照片和视频只在文件区归类。
- 点击标有「阅读」的文件可直接阅读，点「下载原件」保存原文件。其他文件点击后下载。网页和脚本也作为附件下载，不在线执行。服务不做病毒扫描，请谨慎打开来源不明的文件。
- 管理员可移动文件、改名或删除文件夹。删除文件夹会将其中的文件移回「未分类」，保留文件本身。
- 升级时自动更新数据库结构。两处存储都用独立编号和 `.bin` 后缀保存原始内容，同名文件互不覆盖。文件名和文件夹信息保存在主目录的 `library.db`，请一并备份数据库。

### 文档阅读模式

在文件、首页、收藏或管理后台点击文档名称，打开只读窗口。可放大、缩小，关闭后回到原列表。文档只在家庭服务器上解析，不会上传到第三方。Android 客户端使用同一个网页，更新服务器并重新连接即可。

| 文件类型 | 阅读方式 | 在线阅读大小上限 |
| --- | --- | --- |
| PDF | 按页查看原版面，点击翻页按钮或按左右方向键 | 128 MiB |
| DOC、DOCX、ODT、XLSX、PPTX | 提取文字、表格值或幻灯片文字，省略图片、样式和复杂排版 | 32 MiB |
| TXT、MD、Markdown、CSV、TSV、LOG | 纯文本，支持 UTF-8、带字节序标记的 UTF-16 和 GB18030 | 2 MiB |

阅读模式根据文件名后缀识别格式。加密、损坏、内容过大或解析超时的文档可下载后使用本地应用打开。阅读限制不影响上传和原件下载。Docker 镜像已包含所需依赖，直接用 Python 运行时请更新 requirements.txt 中的依赖，旧版 DOC 还需要系统安装 antiword。

## 收藏文件夹

打开「收藏」→「新建文件夹」，输入名称（例如「周末想看」）并创建。点击「全部收藏」，通过照片、电影或单集的「⋯」→「移至收藏文件夹」选择目标。其他页面也可以通过「⋯」→「收藏到文件夹」直接加入。点击文件夹可在其中搜索、排序和浏览。

- 每项收藏最多放入一个文件夹。原有收藏和直接点爱心新增的收藏归入「未分类」。移回「未分类」保留收藏状态，取消收藏会同时移出文件夹。
- 全家可以新建和整理收藏。管理员可选中文件夹后点铅笔改名或删除。删除文件夹后，内容回到「未分类」，仍然保留收藏。
- 收藏文件夹保存在 `library.db` 中。整理收藏不会移动主存储或备份中的文件，也不改变照片所属相册。

## 家庭相册

1. 打开「照片」，点「新建相册」，输入名称后点「创建」。空相册也会保留，全家都能看到。
2. 进入相册点「上传」，或从首页点「上传」后在「照片相册」中选择已有相册。也可以直接在上传窗口新建相册，创建后会自动选中。
3. **先选相册，再选文件**。选择或拖入多张照片后会自动开始上传。混合上传时只有照片加入相册，电影仍进入电影库。

每张照片最多属于一个相册。未指定相册的照片和升级前的照片都能在「全部照片」和「未分类」中找到。点击相册封面即可在相册内搜索、排序和连续看图。封面采用相册里最新上传的照片。

管理员登录后，回到「照片」页，点击已上传照片的「⋯」→「更改相册」即可整理旧照片。选中相册后点名称旁的铅笔可改名或删除相册。**删除相册会将照片移回「未分类」，保留原件和收藏。** 暂停家庭上传时，普通成员仍可查看相册，不能新建相册或上传照片。

升级前请备份数据。已使用宿主机目录挂载的 Docker 部署请先[配置备份目录](#已有部署新增备份目录)，旧版命名卷请先[迁移数据](#从旧版命名卷迁移)。启动时自动更新 `library.db`，相册名称和归属都保存在数据库中。

## 搜索电影与上传电视剧

- **搜索电影**。点击「电影」，在顶部输入片名或文件名。多个关键词用空格分开，顺序不限，英文不区分大小写。例如输入「落日 海边」可找到「海边的落日」。搜索只在家庭媒体库内进行，电影页不混入电视剧。新版上传的电影在重命名后仍可按原文件名查找。
- **上传电视剧**。点击「上传」→「电视剧」，也可在「电视剧」页面直接点「上传」。填写剧名、季号和起始集号，选择同一季的一个或多个视频。系统按文件名中的数字排序，从起始集号连续编号。缺集时可逐个修改集号，确认对应关系后点「开始上传」。同一剧名、同一季不允许重复集号，已有文件不会被覆盖。
- **选集与添加新集**。首页和「电视剧」页按剧名展示，进入后可切换季、点击播放或「添加剧集」。已上传的剧集按季号、集号顺序连续播放，最后一集结束后停止。可以用剧名、文件名、集名或 `S02E10` 查找剧集。在一部剧的详情页内，只搜索选中的一季。
- **从旧版升级**。先备份数据。Docker 旧版命名卷需[迁移到宿主机目录](#从旧版命名卷迁移)。用新版代码重启服务，数据库会自动增加剧集字段。原有视频仍归类为电影，旧版没有保存的原文件名无法还原。

## 删除文件

普通成员可以删除任意成员上传的照片、电影、电视剧单集和普通文件。在文件的「⋯」菜单中选择「删除」，或打开照片、电影、单集视频，点击预览页顶部的垃圾桶。确认后全家都无法在媒体库中访问该资源。管理员也可从 `/admin` 的「媒体管理」删除文件。

**未设置 `HOME_PASSWORD` 时，任何能访问网站的人都能删除资源。** 请只向可信的家庭网络开放服务。暂停上传不会暂停删除。

普通成员删除时会移除主存储中的原件、封面和媒体库记录，保留已有备份。管理员默认也保留备份，如需同时清理两处，可勾选「同时删除备份中的原件和封面」，核对文件名后点击「删除两份文件」。**此操作无法撤销**，每次打开确认框都会重置勾选。删除一集不影响其他集，删除照片不影响所属相册。移除内置示例只删除数据库记录。

## 管理后台

从首页点击右上角猫咪头像 → **管理后台**，也可以在网站地址后加 `/admin`。如果设置了家庭访问密码，先通过浏览器的家庭验证，再输入独立的管理员密码。整个家庭空间共用一个管理员身份，无默认密码。

**首次设置或重置**　请在部署网站的主机上进入项目目录。以下命令按部署方式二选一，按提示输入两次新密码，输入时终端不会回显。请使用 10 至 512 个字符，且与家庭密码不同。

Docker Compose 部署，先启动容器，再执行：

```sh
docker compose exec home-space python -m backend.admin
```

直接用 Python 部署，在相同的虚拟环境和 `HOME_DATA` 设置下执行：

```sh
python -m backend.admin
```

回到后台点击「已设置，前往登录」。命令只在本机数据库中保存加盐的密码哈希，无需重启。再次执行会重置密码并使原有会话失效。登录有效期 8 小时，重启服务后需要重新登录。公用设备使用完毕后请点击「退出管理」。

也可以通过 `HOME_ADMIN_PASSWORD` 配置独立密码。非空时环境变量优先，命令行设置功能暂停，移除变量后先前本地设置的密码会恢复。修改环境变量后需重启服务，Compose 需执行 `docker compose up -d`。请勿将密码写入仓库。

| 操作 | 家庭成员 | 管理员 |
| --- | --- | --- |
| 浏览、搜索、收藏、创建收藏文件夹、整理收藏、下载 | 可以 | 可以 |
| 新建相册和文件夹、上传媒体和普通文件 | 默认允许，管理员可暂停 | 可以 |
| 管理相册和文件夹、移动照片和普通文件、重命名或删除收藏文件夹 | 不允许 | 可以 |
| 从媒体库删除任意资源 | 可以，保留已有备份 | 可以，默认保留已有备份 |
| 修改资源名称、删除资源时同时清除备份 | 不允许 | 可以 |
| 显示或隐藏示例、调整上传权限 | 不允许 | 可以 |
| 查看磁盘用量、按大小整理文件 | 不允许进入后台 | 可以 |

后台列出可见媒体，电视剧按单集管理。点击媒体名可预览，点击文档名可直接阅读，点下载图标可保存原件。存储空间面板显示主存储和备份存储的路径、所在磁盘用量和可用空间。两个目录位于同一分区时，两行显示的是同一份剩余空间。家庭原件大小只统计媒体库中上传的原始文件，不包括备份、封面、数据库和示例。暂停上传只影响新请求，已开始的上传可继续。共享设置变更后其他设备刷新即可看到。

升级时保留原数据目录或按下方说明迁移旧卷。未设置管理员密码前，重命名、同时删除备份与修改共享设置均不可用。管理员密码不能代替网站的访问密码，请只在可信内网使用，推荐通过 HTTPS 访问。

## 方式一 · 用 Docker Compose 部署到家里的电脑或 NAS

两个存储位置都在宿主机的 `.env` 中填写。建议把目录放在**两块独立硬盘**上，同一块硬盘的两个目录无法防止整盘损坏。更改路径后要重新创建容器，管理后台只显示路径和状态。

| 配置 | 默认宿主机目录 | 容器内目录 | 保存内容 |
| --- | --- | --- | --- |
| `HOME_DATA` | `./data` | `/data` | 原件、封面、`library.db`（含相册、收藏、剧集信息和本地管理员密码哈希） |
| `HOME_BACKUP` | `./backup` | `/backup` | 新上传的原件和封面，与主目录中的文件同名 |

新上传的每张照片、每部电影、每一集电视剧和每个普通文件都会分块写入两个目录。只有两份原件和相应封面（普通文件无封面）都保存成功后，文件才出现在媒体库中。任一目录不可写、空间不足或发生写入错误时，上传会失败，系统会尝试清理本次产生的文件。排除故障后请重新上传。网站删除文件时默认保留备份。**双份保存不包括数据库，仍需[定期备份完整数据](#格式存储与备份)。**

### 媒体目录结构

主存储和备份存储使用相同的媒体子目录，第一次写入时自动创建。以下示例省略了部分封面文件。

```text
data/
├── library.db                  主目录独有的数据库
├── files/
│   ├── <编号>.bin               未分类文件
│   └── 家庭资料-8b3e7a12/
│       └── <编号>.bin
├── images/
│   ├── <编号>.jpg               未分类照片
│   └── 春游-3a8c1f20/           相册名称和相册编号前 8 位
│       ├── <编号>.png
│       └── <编号>.cover.jpg
├── movies/
│   └── <编号>.mp4               电影
└── tv/
    └── <编号>.mp4               电视剧分集
```

原件和封面放在同一目录，使用系统编号避免同名文件相互覆盖。网页仍显示原有标题。相册名称中的路径分隔符等特殊字符会在目录名中替换为下划线。请通过网站整理照片，避免手动改动目录名或使用符号链接。

移动照片、重命名或删除相册时，两处存储中对应的原件和封面会一起移动。删除相册后，照片回到 `images/`。从媒体库删除单个文件时，默认将备份保留在删除时的路径。

### 整理旧版根目录中的文件

沿用原来的两个挂载路径即可。旧文件仍可直接浏览和下载。若想把它们也按分类整理，先备份数据，更新代码后在项目目录执行以下命令。

```sh
docker compose build
docker compose stop
docker compose run --rm --no-deps home-space python -m backend.organize
docker compose up -d
```

直接运行 Python 时，先停服，沿用相同的 `HOME_DATA` 和 `HOME_BACKUP` 环境变量，执行 `python -m backend.organize` 后再启动服务。整理只移动数据库中已登记的媒体和已有备份，不会补建缺失的备份。遇到目标文件冲突会停止，已完成的项目保留，排查后可重复执行。

### 已有部署新增备份目录

如果旧版本使用 Docker 命名卷，请先看[从旧版命名卷迁移](#从旧版命名卷迁移)。已挂载宿主机主目录时，保留原 `HOME_DATA` 和其他设置，先备份并停止旧服务。更新代码，在已有 `.env` 中新增 `HOME_BACKUP=./backup`，或指定另一块硬盘上的新目录，例如 `HOME_BACKUP=/mnt/disk2/home-space`。

下例用于新建空备份目录。自定义路径时请同步替换 `mkdir` 的参数。先确认目标硬盘已挂载。已有可写备份目录可跳过建目录和改权限。

```sh
mkdir -m 750 ./backup
docker compose build
docker compose run --rm --no-deps --user 0 home-space sh -ec '
  test -z "$(ls -A /backup)" || { echo "备份目录非空，已停止"; exit 1; }
  chown homeapp /backup
'
docker compose up -d
```

**旧文件不会自动补拷。** 若要同步旧原件和封面，可在服务停止、备份目录为空时、执行上面的 `docker compose up -d` 之前运行以下命令。请确认主目录只用于本项目，并预留足够的存储空间。

```sh
docker compose run --rm --no-deps home-space sh -ec '
  test -s /data/library.db
  test -z "$(ls -A /backup)" || { echo "备份目录非空，已停止"; exit 1; }
  for dir in images movies tv files; do
    if test -d "/data/$dir"; then cp -R "/data/$dir" /backup/; fi
  done
  find /data -maxdepth 1 -type f ! -name "library.db*" -exec cp -t /backup -- {} +
'
```

### 首次部署

1. 在主机上安装 Docker 和 Compose v2。进入包含 `compose.yaml` 的目录，将 [`.env_example`](.env_example) 复制为同目录下的 `.env`（已有配置请勿覆盖）。首次构建需联网下载镜像和依赖。
2. 编辑 `.env`。下例请把 `HOME_HOST` 替换为主机内网 IP，另行设置家庭密码 `HOME_PASSWORD`。不设置家庭密码时，任何能连接网站的设备均可查看和下载文件，默认还可以上传。

   ```dotenv
   HOME_HOST=192.168.1.20
   HOME_PORT=3000
   HOME_DATA=./data
   HOME_BACKUP=./backup
   HOME_MAX_MB=20480
   ```

   相对路径以 `compose.yaml` 所在目录为准。也可以填写绝对路径，如 `HOME_DATA=/mnt/disk1/home-space` 和 `HOME_BACKUP=/mnt/disk2/home-space`，下方建目录的路径也要同步修改。两个目录必须分开，不能指向同一个目录或相互包含。主目录需要支持 SQLite 文件锁。请使用默认的 Git 忽略目录或源码目录外的专用目录。不要挂载整个硬盘、项目根目录或网站静态资源目录。宿主机目录不存在时 Compose 会拒绝启动。

3. **仅对新的空目录**执行下列命令。容器以 `homeapp`（UID 10001）运行。一次性权限设置只改变空目录的所有者，不递归修改文件。已有可写数据目录请跳过建目录和改权限，仅执行构建。

   ```sh
   mkdir -m 750 ./data ./backup
   docker compose build
   docker compose run --rm --no-deps --user 0 home-space sh -ec '
     for dir in /data /backup; do
       test -z "$(ls -A "$dir")" || { echo "目录非空，已停止"; exit 1; }
       chown homeapp "$dir"
     done
   '
   ```

   模式 `750` 允许目录所属组读取和进入，请确保该组可信。Rootless Docker 会映射 UID，宿主机看到的所有者可能不是 10001。若 NAS 使用 ACL 或不支持 `chown`，请在存储管理界面给容器映射后的用户授予两个目录的读写权限。可运行 `docker compose run --rm --no-deps home-space sh -ec 'for d in /data /backup; do test -r "$d"; test -w "$d"; test -x "$d"; done'` 检查，不要使用 `chmod 777`。

4. 启动后在同一局域网访问网站，例如 `http://192.168.1.20:3000`。如启用家庭密码，用户名为 `home`。管理员密码见[管理后台](#管理后台)。

   ```sh
   docker compose up -d
   docker compose logs --tail 30
   ```

### 从旧版命名卷迁移

1. 在**原部署目录**停止服务并记录旧容器实际挂载的卷名。以下命令适用于 Linux / macOS 的 Shell。保留原卷，并提前备份到安全位置。不要执行 `docker compose down -v`。

   ```sh
   docker compose stop
   OLD_VOLUME=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$(docker compose ps -aq home-space)")
   docker volume inspect "$OLD_VOLUME"
   ```

   如果旧容器已经移除，用 `docker volume ls --filter label=com.docker.compose.volume=media` 找到原项目的卷，手动设置 `OLD_VOLUME` 为实际卷名。无法确认卷名时请停下核对。

2. 更新项目文件，保留原 `.env`。按上方首次部署的第 2、3 步配置、创建**新的空目录**并构建镜像，先不要启动网站。
3. 在同一终端执行以下命令。旧卷以只读方式挂载，目标非空或旧库缺失时停止复制。

   ```sh
   docker volume inspect "$OLD_VOLUME" >/dev/null &&
   docker compose run --rm --no-deps -v "$OLD_VOLUME:/old:ro" home-space sh -ec '
     test -f /old/library.db || { echo "未找到旧数据库"; exit 1; }
     test -z "$(ls -A /data)" || { echo "目标目录非空"; exit 1; }
     cp -R /old/. /data/
     test -s /data/library.db
   '
   ```

4. 复制成功后执行 `docker compose up -d`，检查照片、视频和后台登录。若复制失败，请保留旧卷和已复制的文件，排查权限与可用空间后换一个新的空目录重试。日后更换宿主机目录也需停服并复制完整目录。

### 网络和日常维护


- 可用 Windows 的 `ipconfig`、Linux 的 `hostname -I` 或路由器设备列表查看主机地址。建议在路由器中为主机保留固定地址。避免使用容器、虚拟网卡或回环地址。
- 只允许受信任的家庭网段访问网站端口。默认监听所有 IPv4 网卡，**不要做公网端口映射**。HTTP Basic 只做身份验证，明文 HTTP 不提供传输加密。如有访客设备，请隔离访客网络，使用防火墙和带 HTTPS 的内网反向代理。反代需允许足够大的请求体、关闭上传缓冲并转发 Range。
- 点击右上角猫咪头像，登录「管理后台」后可关闭「显示示例照片与短片」，即可只显示自己的媒体。此设置由全家共享。内置 9 张示例照片和 3 部无声相册短片，使用 AI 生成的素材，保存在 `backend/examples/`。
- 使用 `docker compose stop` 停止，`docker compose start` 恢复。更新代码或更改配置后重新执行 `docker compose up -d --build`。删除或重建容器不会删除绑定目录，但手动删除宿主机文件会直接影响媒体库。

## 方式二 · 直接用 Python 运行

推荐 Python 3.12。安装 FFmpeg，并确保 `ffmpeg -version` 和 `ffprobe -version` 可用。Debian/Ubuntu 可使用 `sudo apt install ffmpeg antiword python3-venv`。在项目根目录执行：

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Windows PowerShell 可用 `py -3.12 -m venv .venv`，然后用 `.venv\Scripts\python.exe` 代替上述两条命令中的 `python`。直接运行时从系统环境变量读取配置，**不会加载 Compose 的 .env 文件**。可在启动前通过终端或服务管理器设定：

| 环境变量 | 默认值 | 含义 |
| --- | --- | --- |
| HOME_HOST | 0.0.0.0 | 网站监听地址。建议指定家庭网卡地址 |
| HOME_PORT | 3000 | 网站端口 |
| HOME_PASSWORD | 空 | 可选共享密码，用户名固定为 home |
| HOME_ADMIN_PASSWORD | 空 | 可选管理员密码，优先于命令行设置的密码 |
| HOME_MAX_MB | 20480 | 单个文件上限，单位 MiB |
| HOME_DATA | 项目下的 data 目录 | 原件、封面和 SQLite 数据库目录，建议用绝对路径 |
| HOME_BACKUP | 项目下的 backup 目录 | 备份新上传的原件和封面，建议指定另一块硬盘的绝对路径 |
| API_PORT | 8765 | 仅在本机监听的 API 端口 |

直接运行 Python 时，可先设置 `export HOME_DATA=/mnt/disk1/home-space` 和 `export HOME_BACKUP=/mnt/disk2/home-space`。未设置 `HOME_BACKUP` 时，如果主目录名为 `data`，使用同级的 `backup`，否则使用同级的 `主目录名-backup`。Python 启动时会创建缺失的目录，请先核实磁盘挂载。运行中目录丢失或被替换时，上传会失败，请确认挂载和原始数据后再重启。

## 前后端分离

- `python -m backend.server` 单独启动 Python 媒体 API，监听本机回环地址。SQLite 管理元数据，Pillow 校验图片并处理旋转方向，FFmpeg/ffprobe 检测视频、提取封面和时长。大文件分块写入，原件和封面就绪后才写入数据库。
- `python -m frontend.server` 单独启动 Python 网站服务。浏览器加载 `frontend/static/` 中的 HTML、CSS 和原生 JavaScript，通过同源 `/api/` 流式转发访问后端。家庭网络只需开放网站端口。API 依赖网站层的访问认证，**请勿单独对外开放 API 端口**。
- `python run.py` 一次启动两个独立进程。Docker 也使用这一入口。前后端均可独立开发，无需 Node 或前端打包。

| 接口 | 功能 |
| --- | --- |
| GET /api/media | 媒体列表 items、相册列表 albums、文件夹 fileFolders、收藏文件夹 favoriteFolders、共享设置和单文件大小上限 |
| POST /api/favorite-folders | 提交 name 新建全家共享的收藏文件夹，重名返回 409 |
| PATCH /api/favorite-folders/{id} | 管理员提交 name 重命名文件夹 |
| DELETE /api/favorite-folders/{id} | 管理员删除文件夹，保留收藏并清空 folder_id |
| POST /api/albums | JSON 提交 name（1 至 60 个字符），成功返回 id 和 name。重名返回 409 |
| PATCH /api/albums/{id} | 仅管理员可提交 name 重命名相册 |
| DELETE /api/albums/{id} | 仅管理员可删除相册，照片的 album_id 置为 null |
| POST /api/file-folders | JSON 提交 name 创建共享文件夹 |
| PATCH /api/file-folders/{id} | 管理员提交 name 重命名文件夹 |
| DELETE /api/file-folders/{id} | 管理员删除文件夹，保留文件 |
| POST /api/files?name=文件名 | 文件名 URL 编码，可附带 file_folder_id。请求体为原始字节，需提供 Content-Length |
| POST /api/media?name=文件名 | 请求体为文件原始字节，需提供 Content-Length，文件名 URL 编码。照片可附带查询参数 album_id 指定已有相册。上传单集时同时传入查询参数 series（剧名）、season 和 episode（均为 1 至 9999 的整数），重复集号返回 409 |
| GET /api/media/{id}/cover | JPEG 封面，普通文件无封面 |
| GET /api/media/{id}/read | 支持阅读的文档返回正文 text 或 PDF 总页数 pages。PDF 附加查询参数 page（从 1 开始）返回该页 JPEG |
| GET /api/media/{id}/file | 原件，普通文件按附件下载，支持 HEAD 和单段 Range 请求 |
| PATCH /api/media/{id} | 可更新 favorite，指定 folder_id 自动收藏，传 null 移回未分类。仅管理员可更新 title 或为已上传的照片指定 album_id、为普通文件指定 file_folder_id（传 null 移回未分类） |
| DELETE /api/media/{id} | 所有成员可删除，默认保留备份。仅管理员可用查询参数 `deleteBackup=true` 同时删除备份原件和封面 |
| PATCH /api/settings | 仅管理员可更新 showSamples 或 allowUploads 布尔值 |
| GET /api/admin/session | 检查密码是否已配置及当前管理会话状态 |
| POST /api/admin/login | JSON 提交 password，成功后使用 HttpOnly 会话 Cookie |
| POST /api/admin/logout | 注销当前会话 |
| GET /api/admin/overview | 仅管理员可查看磁盘容量、媒体清单和共享设置 |

写请求都需要 `X-Home-Space: 1` 请求头。此头用于防止跨站表单提交，不能代替密码。

## 格式、存储与备份

- 照片页支持 JPEG、PNG、WebP、GIF，单张上限 6400 万像素。HEIC 请先导出为 JPEG。
- 电影和电视剧页支持 MP4、MOV、M4V（H.264、AV1 或 VP9）和 WebM（VP8、VP9 或 AV1）。直接播放原件，不自动转码。浏览器能否解码画面与声音取决于设备，推荐 MP4 + H.264 + AAC。遇到 MKV、HEVC 或没有声音时，可在本机转换后上传：
  ```sh
  ffmpeg -i input.mkv -map 0:v:0 -map '0:a:0?' -c:v libx264 -pix_fmt yuv420p -crf 21 -c:a aac -movflags +faststart output.mp4
  ```
- 上传视频前确认磁盘空间足够。单文件默认上限 20 GiB，上传中断后需重新选择文件。请只上传可信且有权共享的内容。
- 建议定期备份到另一块磁盘。Docker 部署先执行 `docker compose stop`，完整复制宿主机的 `HOME_DATA` 目录到新的备份目录，再执行 `docker compose start`。若宿主机账户无权读取，可在停止后使用 `docker compose cp home-space:/data/. ../home-space-backup-01` 导出到新的私有目录，备份请勿提交到 Git。
- Python 模式停止服务后复制整个数据目录。恢复完整媒体库时保证原件、封面和 `library.db` 来自同一次备份，且运行账户有读写权限。不要让两个服务实例同时写同一个目录。
- 主目录的个别原件或封面丢失、数据库记录仍在时，停服后可从 `HOME_BACKUP` 按相同的相对路径复制文件回主目录。若已在网站删除记录，可重新上传备份中的原件。网站不会自动清除备份文件，请定期检查备份盘剩余容量。需要彻底清除文件时，另行检查备份目录和历史快照。

## 验证

安装依赖后在项目根目录执行：

```sh
python -m unittest discover -v tests
```

可选浏览器验证需要 Playwright 和 Chromium，测试使用临时数据目录。请保持 13001、13002 端口空闲。

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```
