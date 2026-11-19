#!/bin/sh
set -eu
stage=$1
version=$2
case "$stage" in
    /home/*/.eto-stage) ;;
    *) echo "Unexpected staging path" >&2; exit 2 ;;
esac
case "$version" in
    ''|*[!0-9a-f]*) echo "Invalid release hash" >&2; exit 2 ;;
esac
root=/opt/eto-gateway
release=$root/releases/$version
if ! id eto-gateway >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --shell /usr/sbin/nologin eto-gateway
fi
install -d -m 0755 "$root/releases" "$release"
install -d -m 0750 -g eto-gateway /etc/eto-gateway
sha256sum "$stage/source.tar" | cut -d ' ' -f1 | grep -Fx "$version"
tar -xf "$stage/source.tar" -C "$release" --no-same-owner
python3 -m venv "$release/.venv"
"$release/.venv/bin/python" -m pip install --disable-pip-version-check -r "$release/requirements.txt"
"$release/.venv/bin/python" -m compileall -q "$release/eto_gateway"
install -g eto-gateway -m 0640 "$stage/password" /etc/eto-gateway/mqtt-password
install -g eto-gateway -m 0640 "$stage/gateway.json" /etc/eto-gateway/gateway.json
install -m 0644 "$stage/ca.crt" /etc/eto-gateway/ca.crt
install -m 0755 "$stage/eto-arm" /usr/local/sbin/eto-arm
install -m 0644 "$stage/eto-gateway.service" /etc/systemd/system/eto-gateway.service
ln -sfn "$release" "$root/current"
systemd-analyze verify /etc/systemd/system/eto-gateway.service
systemctl daemon-reload
/usr/local/sbin/eto-arm off
systemctl enable eto-gateway.service
systemctl restart eto-gateway.service
systemctl is-active eto-gateway.service
