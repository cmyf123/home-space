# 拾光小家 Android 客户端

[下载签名版 APK](../frontend/static/home-space.apk) · 应用 ID `cn.home.space` · Android 8.0 及以上。请将 Android System WebView 更新到最近可用版本（建议 Chromium 120 以上）。

1. 手机连接服务器所在的局域网，安装 APK。若安装器提示，请仅允许可信来源安装，安装后可以关闭该权限。
2. 1.1 版固定连接 `http://192.168.31.58:2000`，不读取旧版保存的地址。请确认手机浏览器能访问该地址。使用 Docker Compose 时，若宿主机地址为 `192.168.31.58` 且直接映射端口，请设置 `HOME_PORT=2000`。
3. 只需输入家庭访问密码（`HOME_PASSWORD`），未配置时可留空。应用自动使用账号 `home`，不保存密码。HTTP 会明文传输凭据和文件，请只在可信家庭网络使用。
4. 在首页按系统返回键可重新登录。切换设备或交给他人前，请在管理后台退出管理员会话。WebView 会保留网站 Cookie 和缓存。

原生 Java 连接页通过 `/api/admin/session` 检查服务和家庭密码。主体使用系统 WebView 加载服务器上的界面，依赖网络连接。文件选择和保存使用系统文档选择器，无需申请访问整个存储空间。大文件传输请保持应用打开，离线浏览和后台续传暂不支持。媒体格式受系统 WebView 和设备解码器限制。

## 从源码构建

若要更换内置地址，请修改 `src/cn/home/space/Server.java` 的单参数构造函数，更新对应测试并重新打包。

在 Linux 上安装 JDK 17 或 21、zip、Android SDK Platform 35 和 Build Tools 35.0.0。无需 Gradle。于仓库根目录执行：

```bash
export ANDROID_HOME="$HOME/Android/Sdk"
read -rs -p "签名密码（至少 6 位） " HOME_SPACE_STORE_PASS
export HOME_SPACE_STORE_PASS
./android/build.sh
unset HOME_SPACE_STORE_PASS
```

产物为 `android/build/home-space.apk`。首次运行生成 `android/build/home.jks`，请将自己的签名文件和密码分开妥善备份，切勿提交。也可用环境变量 `HOME_SPACE_KEY` 指定已有的单密钥签名库。发布自建版时可将已验证的 APK 复制到 `frontend/static/home-space.apk` 并重新构建容器。

仓库中的 1.1 APK 与 1.0 使用相同签名，可直接覆盖安装，私钥不随仓库分发。Android 要求覆盖安装时签名相同。换用自行签名的版本需先卸载原客户端，本机设置会清空，服务器文件不受影响。后续发布应保留相同签名并递增 Manifest 中的 versionCode。

## 验证

安装项目 Python 依赖后，在仓库根目录运行 `./android/tests/check.sh`。测试会临时使用本机 14850 和 14851 端口，检查地址解析、权限、媒体列表、上传、下载和双份文件。该测试在 JVM 和隔离的 Python 服务之间运行。真机验收时还应测试文档多选、保存位置、横竖屏、视频全屏和系统返回键。
