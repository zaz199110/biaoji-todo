# 一次性：登录 GitHub CLI 并通过 SSH 创建/推送仓库
# 在项目根目录执行: .\scripts\setup-github.ps1

$ErrorActionPreference = "Stop"
$RepoName = "miaoji-todo"
$Owner = "zaz199110"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")

Set-Location $Root

Write-Host ">> 设置 gh 使用 SSH 协议..."
gh config set git_protocol ssh

Write-Host ">> 检查 gh 登录状态..."
gh auth status 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "尚未登录 GitHub CLI，启动浏览器授权（SSH 协议）..."
    gh auth login --hostname github.com --git-protocol ssh --web --skip-ssh-key
}

Write-Host ">> 创建远程仓库并推送..."
gh repo create $RepoName `
    --public `
    --description "Meeting minutes to Feishu tasks via lark-cli and Kimi" `
    --source=. `
    --remote=origin `
    --push

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "完成: https://github.com/$Owner/$RepoName"
}
