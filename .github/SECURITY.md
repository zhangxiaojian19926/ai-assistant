# 安全策略

## 🔒 支持的版本

| 版本 | 支持状态 |
| ------- | ------------------ |
| 0.3.x   | ✅ 积极支持 |
| 0.2.x   | ⚠️ 安全修复 |
| < 0.2   | ❌ 不再支持 |

## 🛡️ 报告安全漏洞

**请不要在公开的 Issue 中报告安全漏洞。**

### 报告方式

1. **邮箱**: security@example.com
2. **加密邮件**: 使用我们的 PGP 密钥（可选）

### 报告内容

请包含以下信息：

- 漏洞描述
- 复现步骤
- 影响范围
- 可能的修复方案（可选）

### 响应时间

- **确认报告**: 24 小时内
- **初步评估**: 72 小时内
- **修复时间**: 根据严重程度
  - 🔴 严重: 7 天
  - 🟠 高危: 14 天
  - 🟡 中危: 30 天
  - 🟢 低危: 下个版本

### 披露政策

- 不要公开披露
- 等待修复发布
- 协调披露时间

## 🔐 安全最佳实践

### API Key 管理

```bash
# 生成强密钥
openssl rand -hex 32

# 环境变量
export API_KEY="your-secure-key"

# 不要硬编码
# ❌ API_KEY = "hardcoded-key"
```

### Docker 安全

```bash
# 使用非 root 用户
USER appuser

# 禁用网络
--network none

# 资源限制
--memory 256m --cpus 1.0
```

### 生产环境

- ✅ 启用 HTTPS
- ✅ 启用认证
- ✅ 启用 Docker 隔离
- ✅ 定期更新依赖
- ✅ 监控和日志

## 📋 安全检查清单

- [ ] 修改默认 API_KEY
- [ ] 启用 ENABLE_AUTH=true
- [ ] 启用 USE_DOCKER=true
- [ ] 配置 HTTPS
- [ ] 设置 ENV=production
- [ ] 定期安全扫描

## 🔗 相关资源

- [安全文档](../docs/SECURITY.md)
- [安全配置](../.env.example)
- [安全测试](../tests/test_security.py)

---

感谢你帮助保护 AI Assistant 的安全！🙏
