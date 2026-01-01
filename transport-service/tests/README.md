# Transport Service Tests

This directory contains all test files for the transport service (restaurant recommendations with LLM).

## Test Files

### `test_llm_debug.py`
**Purpose**: LLM integration debugging and troubleshooting
- Tests Gemini API connectivity
- Tests quota management
- Tests error handling
- Tests response parsing

**Run**:
```bash
pytest test_llm_debug.py -v
```

### `test_fallback_system.py`
**Purpose**: Tests for the 6-model fallback system
- Tests model rotation on quota exhaustion
- Tests fallback chain (2.5-flash → 2.0-flash → 1.5-flash → exp-1206 → 1.5-pro → 1.0-pro)
- Tests automatic recovery
- Tests key rotation

**Run**:
```bash
pytest test_fallback_system.py -v
```

### `test_1_5_flash.py`
**Purpose**: Specific tests for Gemini 1.5 Flash model
- Tests 1.5 Flash model performance
- Tests response quality
- Tests quota limits
- Tests structured output

**Run**:
```bash
pytest test_1_5_flash.py -v
```

### `test_all_models.py`
**Purpose**: Comprehensive tests across all Gemini models
- Tests all 6 Gemini models
- Compares performance and quality
- Tests structured output consistency
- Benchmarks response times

**Run**:
```bash
pytest test_all_models.py -v
```

## Running All Tests

```bash
# Run all tests
pytest -v

# Run with API key validation
pytest -v --log-cli-level=INFO

# Test specific model
pytest test_1_5_flash.py -v
```

## Test Requirements

Install dependencies:
```bash
pip install pytest pytest-asyncio google-generativeai
```

Set environment variables:
```bash
# .env file
GOOGLE_GEMINI_API_KEY=your_key_here
MODEL_1=key1
MODEL_2=key2
# ... up to MODEL_6
```

## Known Issues & Solutions

See `../docs/LLM_QUOTA_FIX.md` and `../docs/FINAL_SOLUTION.md` for:
- Quota exhaustion solutions
- Rate limit handling
- Fallback system implementation
- Key rotation strategies

## Test Coverage

- ✅ LLM connectivity and authentication
- ✅ Quota management and fallback
- ✅ All 6 Gemini models tested
- ✅ Error handling and recovery
- ✅ Response parsing and validation
