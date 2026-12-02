# 签名配置托管

GitHub 的 `main/config.json` 是已发布的签名配置。仓库所有者批准发布后，
GitHub Actions 中的 `Publish signed configuration` 会同步到 GitFlic 和 SourceCraft。
只提交到 `staging` 的配置留在暂存分支。

- [GitFlic 配置直链](https://gitflic.ru/project/client-config-feed/client-config/blob/raw?file=config.json&branch=main)
- [SourceCraft 配置直链](https://sourcecraft.dev/api/file/rusboost/client-config/config.json?rev=main)

GitFlic 使用仓库的 `GITFLIC_PUSH_AUTH`。SourceCraft 的 `SOURCECRAFT_TOKEN` 保存
SourceCraft 签发的原始令牌。该令牌需要对 `rusboost/client-config` 的
`main` 分支有推送权限。生产文件有变化时，流程会先预检两边的推送，再更新 GitHub
和镜像。如果其中一处更新失败，可以重试同一次发布。

从 `main` 运行并选择 `verify`，可以比较当前的签名载荷，并用 Git dry-run
检查两个镜像的推送权限。
这个操作不会写入 GitHub 或镜像。

德国和波兰的定时同步已停用，既有静态文件仍通过
`/application/client-config.signed.json` 提供给旧版本客户端。
`sync_static_mirror.py` 会验证 Ed25519 签名、有效期和版本号，适用于可运行
Python 和 OpenSSL 的主机。
