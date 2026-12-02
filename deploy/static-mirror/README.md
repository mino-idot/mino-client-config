# 静态配置镜像

德国和波兰通过 systemd 定时读取 GitHub `mino-idot/mino-client-config`
的 `main/config.json`，并从各自的 `/application/client-config.signed.json` 提供文件。
同步前验证 Ed25519 签名、有效期及版本号。下载或验证失败时保留上一份已验证文件。

将 `scripts/config_feed.py` 和 `scripts/sync_static_mirror.py` 安装到
`/usr/local/lib/rusboost-config-mirror/`，将此目录下的 `.service` 和 `.timer` 安装到
`/etc/systemd/system/`。用 `systemd-analyze verify` 检查文件，再执行
`systemctl daemon-reload` 和 `systemctl enable --now rusboost-config-mirror.timer`。

GitFlic 由 GitHub Actions 中的 `Publish signed configuration` 在批准发布后同步。
镜像只读取已发布的 `main`，所以仅暂存到 `staging` 的配置不会上线。
