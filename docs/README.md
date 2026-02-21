# 📚 Documentation

**AI Travel Agent - Multi-Agent System**  
**Last Updated**: February 21, 2026

---

## 📁 Structure

```
docs/
├── guides/                          📖 Main guides
│   ├── DEPLOYMENT_GUIDE.md              Full deployment walkthrough
│   ├── QUICK_START_GUIDE.md             Get running in 5 minutes
│   ├── PRODUCTION_QUICK_START.md        Production checklist
│   ├── MODEL_CONFIGURATION_GUIDE.md     Gemini model setup
│   └── ENV_CONFIGURATION_GUIDE.md       Environment variables
│
├── architecture/                    🏗️ System design
│   ├── PROJECT_STRUCTURE.md             Service architecture
│   ├── DOCKER_COMPOSE_CLEANUP.md        Docker optimization
│   └── DOCKER_COMPOSE_VALIDATION.md     Compose validation
│
├── optimizations/                   ⚡ Performance
│   └── PERFORMANCE_OPTIMIZATION_SUMMARY.md  70-83% speed improvement
│
├── testing/                         🧪 Testing
│   ├── FULL_SYSTEM_TEST_GUIDE.md        Complete test scenarios
│   └── README.md                        Test overview
│
├── features/                        ✨ Features
│   ├── ACCOMMODATION_FEATURE_SUMMARY.md
│   └── INTELLIGENT_DATE_RECOMMENDATIONS.md
│
└── PROJECT_DOCUMENTATION_RULES.md   📏 Rules for adding docs
```

---

## � Quick Start

| Goal | Document |
|------|----------|
| **Get running** | [Quick Start Guide](guides/QUICK_START_GUIDE.md) |
| **Deploy** | [Deployment Guide](guides/DEPLOYMENT_GUIDE.md) |
| **Configure .env** | [ENV Configuration](guides/ENV_CONFIGURATION_GUIDE.md) |
| **Run tests** | [Test Guide](testing/FULL_SYSTEM_TEST_GUIDE.md) |
| **Performance** | [Optimization Summary](optimizations/PERFORMANCE_OPTIMIZATION_SUMMARY.md) |

---

## 🛠️ Scripts

```
scripts/
├── deployment/
│   ├── rebuild-chat-service.ps1     Rebuild chat service
│   ├── rebuild-service.ps1          Rebuild any service
│   └── restart_chat_service.ps1     Quick restart
│
└── testing/
    ├── test-system.ps1              Full system test
    ├── check_services.py            Health check all services
    ├── test_e2e.py                  End-to-end test
    └── check-root-docs.ps1         Verify doc organization
```

