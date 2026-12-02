# 签名配置托管

GitHub 的 `main/config.json` 是已发布的签名配置。仓库所有者批准发布后，
GitHub Actions 中的 `Publish signed configuration` 会同步到 GitFlic。
只提交到 `staging` 的配置留在暂存分支。

- [GitFlic 配置直链](https://gitflic.ru/project/client-config-feed/client-config/blob/raw?file=config.json&branch=main)
- [SourceCraft 配置直链](https://sourcecraft.dev/api/file/client-config-feed/client-config/config.json?rev=main)

SourceCraft 使用平台的 GitHub 拉取镜像。旧账号注销前，应确认其上游改为
`https://github.com/mino-idot/mino-client-config.git`，并核对两边 `main`
的提交号和签名文件。

德国和波兰的定时同步已停用，既有静态文件仍通过
`/application/client-config.signed.json` 提供给旧版本客户端。
`sync_static_mirror.py` 会验证 Ed25519 签名、有效期和版本号，适用于可运行
Python 和 OpenSSL 的主机。
