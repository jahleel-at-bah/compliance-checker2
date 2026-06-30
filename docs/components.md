# Documentation


# Backend 

## Updater (Abigail)

Retrieves necessary forms from [IRS.gov](irs.gov).


## Golden Datasets & Database (Abigail & Nolan)

Contains all reference files and persisted data (sql). 

## Golden Ruleset(s) (Daniel & Jahleel)

JSON files encoding form/field relationships. Used to verify compliance.

## New Graph Creation (Daniel)

Scripts/Agent(s) handling creation of new rulesets. 


## Compliance Scripts (Everyone)


Scripts verifying compliance using input data (user form/s) and ruleset.

### XML Validation (Nolan & Kirin)

Ensures XML matches XSD.

#### Repair Agent (Kirin)

Corrects repairable syntax errors.

#### Value Dictionary (Jahleel)

Builds runtime dictionary of form values.


### Calculation Check (Jahleel & Daniel)

Utilizes value_dict (.json for now) and ruleset to verify compliance (.py script).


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