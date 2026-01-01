# Chat Service Tests

This directory contains all test files for the chat service.

## Test Files

### `test_follow_up_generator.py`
**Purpose**: Tests for the intelligent follow-up question generator
- Tests trip context extraction
- Tests completion percentage calculation
- Tests follow-up question generation logic
- Tests validation and planner request generation

**Run**: 
```bash
pytest test_follow_up_generator.py -v
```

### `test_conversation_flow.py`
**Purpose**: Integration tests for conversation flow
- Tests realistic user conversation scenarios
- Tests context tracking across multiple messages
- Tests trip planning workflow
- Tests confirmation summaries

**Run**:
```bash
python test_conversation_flow.py
```

## Running All Tests

```bash
# Run all tests
pytest -v

# Run with coverage
pytest --cov=.. --cov-report=html

# Run specific test
pytest test_follow_up_generator.py::test_name -v
```

## Test Requirements

Install test dependencies:
```bash
pip install pytest pytest-cov pytest-asyncio
```

## Test Coverage

Current test coverage focuses on:
- ✅ Follow-up question generation (31/31 tests passing)
- ✅ Trip context extraction
- ✅ Completion percentage calculation
- ✅ Conversation flow simulation

## Adding New Tests

When adding new tests:
1. Follow the naming convention: `test_*.py`
2. Use descriptive test names: `test_feature_scenario()`
3. Add docstrings explaining what is being tested
4. Update this README with test descriptions
