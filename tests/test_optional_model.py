import unittest
from typing import ClassVar, Optional

from src.utils.base import BaseModel, optional_model


class OptionalModelTests(unittest.TestCase):
    def test_skips_classvar_and_model_config_annotations(self):
        class Sample(BaseModel):
            title: str
            tag: ClassVar[str] = "v1"

        created = optional_model("OptionalSample", Sample)
        if isinstance(created, tuple):
            name, kwargs = created
            self.assertEqual(name, "OptionalSample")
            self.assertIn("title", kwargs)
            self.assertEqual(kwargs["title"], (Optional[str], None))
            self.assertNotIn("tag", kwargs)
            self.assertNotIn("model_config", kwargs)
        else:
            self.assertIn("title", created.model_fields)
            self.assertNotIn("tag", created.model_fields)
            self.assertNotIn("model_config", created.model_fields)


if __name__ == "__main__":
    unittest.main()
