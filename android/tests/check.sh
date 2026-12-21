#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
temp=$(mktemp -d)
export HOME_DATA="$temp/data" HOME_BACKUP="$temp/backup" HOME_PASSWORD="测试-home"
export HOME_HOST=127.0.0.1 HOME_PORT=14850 API_PORT=14851
java -m jdk.compiler/com.sun.tools.javac.Main -d "$temp" android/src/cn/home/space/Server.java android/tests/ConnectionTest.java
python run.py &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
url="http://127.0.0.1:$HOME_PORT"
curl -fsS --retry 5 --retry-connrefused -u "home:$HOME_PASSWORD" "$url/api/admin/session" >/dev/null
java -ea -cp "$temp" cn.home.space.ConnectionTest "$url"
cmp "$temp"/data/files/*.bin "$temp"/backup/files/*.bin
