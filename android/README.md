# 拾光小家 Android 客户端

[下载签名版 APK](../frontend/static/home-space.apk) · 应用 ID `cn.home.space` · Android 8.0 及以上。请将 Android System WebView 更新到最近可用版本（建议 Chromium 120 以上）。

1. 手机连接服务器所在的局域网，安装 APK。若安装器提示，请仅允许可信来源安装，安装后可以关闭该权限。
2. 填写浏览器访问网站时的根地址，例如 `http://192.168.1.10:3000`。仅填 IP 时默认使用 HTTP 和 3000 端口。自定义端口按实际填写。不要填手机的 localhost、容器名或后端回环端口 8765。
3. 若配置了 `HOME_PASSWORD`，填写该密码。应用使用家庭账号 `home`，登录后可另行进入管理后台。应用只将连接地址写入偏好设置。HTTP 会明文传输凭据和文件，请仅在可信内网使用，或使用带受信任证书的 HTTPS 根地址。
4. 在首页按系统返回键可更换服务器。切换设备或交给他人前，请在管理后台退出管理员会话。WebView 会保留网站 Cookie 和缓存。

原生 Java 连接页通过 `/api/admin/session` 检查服务和家庭密码。主体使用系统 WebView 加载服务器上的界面，依赖网络连接。文件选择和保存使用系统文档选择器，无需申请访问整个存储空间。大文件传输请保持应用打开，离线浏览和后台续传暂不支持。媒体格式受系统 WebView 和设备解码器限制。

## 从源码构建

在 Linux 上安装 JDK 17 或 21、zip、Android SDK Platform 35 和 Build Tools 35.0.0。无需 Gradle。于仓库根目录执行：

```bash
export ANDROID_HOME="$HOME/Android/Sdk"
read -rs -p "签名密码（至少 6 位） " HOME_SPACE_STORE_PASS
export HOME_SPACE_STORE_PASS
./android/build.sh
unset HOME_SPACE_STORE_PASS
```

产物为 `android/build/home-space.apk`。首次运行生成 `android/build/home.jks`，请将自己的签名文件和密码分开妥善备份，切勿提交。也可用环境变量 `HOME_SPACE_KEY` 指定已有的单密钥签名库。发布自建版时可将已验证的 APK 复制到 `frontend/static/home-space.apk` 并重新构建容器。

仓库中的 1.0 APK 为本次构建签名，私钥不随仓库分发。Android 要求覆盖安装时签名相同。换用自行签名的版本需先卸载原客户端，本机设置会清空，服务器文件不受影响。后续发布应保留相同签名并递增 Manifest 中的 versionCode。

## 验证

安装项目 Python 依赖后，在仓库根目录运行 `./android/tests/check.sh`。测试会临时使用本机 14850 和 14851 端口，检查地址解析、权限、媒体列表、上传、下载和双份文件。该测试在 JVM 和隔离的 Python 服务之间运行。真机验收时还应测试文档多选、保存位置、横竖屏、视频全屏和系统返回键。
