# Documentation


# Backend 

## Updater

Retrieves necessary forms from [IRS.gov](irs.gov).


## Golden Datasets & Database

Contains all reference files and persisted data (sql). 

## Rulesets

JSON files encoding form/field relationships. Used to verify compliance.

## Graph Creation

Scripts handling creation of new rulesets. 

## Compliance Scripts

Scripts verifying compliance using input data (user form/s) and ruleset.

# Tests

Tests to validate appropriate function of system.

## Unit

Individual component testing. Implemented as functions:

```python
# EXAMPLE
import unittest
# -------------------------------
# Code to be tested
# -------------------------------
def add(a, b):
    """Return the sum of two numbers."""
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        raise TypeError("Both arguments must be int or float")
    return a + b
# -------------------------------
# Unit Tests
# -------------------------------
class TestMathOperations(unittest.TestCase):

    def test_add_positive_numbers(self):
        self.assertEqual(add(3, 5), 8)
# -------------------------------
# Run tests
# -------------------------------
if __name__ == "__main__":
    unittest.main()

```

### Unit Test Functions

**Updater**

```python

```


## Integration

# Frontend

...TBD