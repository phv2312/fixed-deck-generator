# Strategy

Use a strategy when there are two or more ways to do the same task.

The examples omit imports.

## Use it when

- You have two or more ways to do the same task, for example export formats, payment providers, or storage backends.
- You expect more variants later.

Do not use it when there is only one variant, or when the variants differ only in data.

## Structure

1. Define the keys as a `StrEnum`. A `ClassVar[str]` key is allowed when plugins define the keys.
2. Define one abstract base class with `ABC` and `@abstractmethod`.
3. Declare the metadata of each strategy as `ClassVar` attributes, for example `KEY`.
4. Put each strategy in its own class. Keep it stateless between calls. Give collaborators to its constructor.
5. Create the strategy instances in the Container.
6. The service gets its strategy, or a mapping of strategies, through its constructor. It never imports a concrete strategy.

```python
class ExportFormat(StrEnum):
    CSV = "csv"
    PDF = "pdf"


class Exporter(ABC):
    """Write a report in one format."""

    KEY: ClassVar[ExportFormat]

    @abstractmethod
    def export(self, report: Report) -> bytes:
        """Return ``report`` in the format of this exporter."""


class PdfExporter(Exporter):
    KEY = ExportFormat.PDF

    def __init__(self, fonts: FontStore) -> None:
        self._fonts = fonts

    def export(self, report: Report) -> bytes: ...
```

Do not branch on a type string with `if`/`elif`. Do not keep a dictionary of free functions.

## Select a strategy

- **The settings select it.** The Container reads the key and gives one strategy to the service.
- **Each request selects it.** The Container gives a `Mapping[ExportFormat, Exporter]` to the service. The entry point converts the user input to `ExportFormat`, so that an unknown value fails at the edge.

Create the mapping explicitly in the Container: `{e.KEY: e for e in (CsvExporter(), PdfExporter(self.fonts))}`. Do not find strategies with import side effects or `__subclasses__()`. Add a test that each enum member has a strategy.

## Dispatch on a closed set of types

When the variants are a closed set of input types, define a union alias, one abstract method for each type, and one `match` statement that ends with `case _: assert_never(node)`. The type checker then finds a missing method and a missing `case`.

## Checklist

- [ ] Do two or more variants exist? If yes, is there a strategy base class with `StrEnum` keys?
- [ ] Are strategies created in the Container, and never found by import side effects?
- [ ] Is there a test that each enum member has a strategy?
