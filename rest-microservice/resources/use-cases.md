# Use Cases — Two Distinct Meanings, Don't Conflate Them

- **Clean Architecture's Use Case** (the book, ch20–22) is a *ring/placement*
  concept: application-specific orchestration of Entities and gateways,
  independent of UI/DB/framework, one level below Entities. It says nothing
  about a class's API shape. Every class under `<app>/services` sits in this
  ring by virtue of its *location* — that placement question is answered
  once, by the package-layout table in `SKILL.md`, and doesn't depend on
  which classes in it also implement the convention below.
- **`commons.use_cases.UseCase`/`AsyncUseCase[T_In, T_Out]`** is a separate,
  narrower *local convention*: a callable base class (`ABC`, abstract
  `execute(self, request: T_In) -> T_Out`, `@final __call__` delegating to
  it) for a use case whose *public contract* reduces to one input and one
  output.

  ```python
  class AsyncUseCase[T_In, T_Out](ABC):
      @final
      async def __call__(self, request: T_In) -> T_Out:
          return await self.execute(request)

      @abstractmethod
      async def execute(self, request: T_In) -> T_Out: ...
  ```

- **The test for whether a `services/` class should implement it**: does the
  class have more than one distinct public operation? Does it have no
  meaningful output (a void, side-effecting check)? Either disqualifies it —
  stay a plain `@service`. Neither disqualifies it — implement
  `UseCase`/`AsyncUseCase`, **regardless of how many dependencies, how much
  internal orchestration it takes to produce that output, or how many
  arguments the operation itself needs**. The number of inputs never
  disqualifies a class from this test — it only decides what `T_In` is:

  - Zero arguments: `T_In` is `None` directly, no wrapper DTO required just
    to have one.
  - One argument: `T_In` is that argument's own type.
  - More than one argument: wrap them in a small request DTO (a `models/`
    class, or a `BaseModel` local to the use case) and that DTO is `T_In` —
    **do not** fall back to a plain `@service` with several keyword
    parameters just because there's more than one value to pass in. A class
    with one operation and a meaningful return value implements
    `UseCase`/`AsyncUseCase` no matter how many parameters that one
    operation takes:

    ```python
    # WRONG — single operation, meaningful output, multiple kwargs used as
    # an excuse to skip AsyncUseCase and keep a named method instead
    @service
    class PlaceOrderService:
        async def place(self, *, product_id: str, quantity: int) -> PlacedOrder: ...

    # RIGHT — the two inputs become one request DTO, which is T_In
    class OrderPlacement(BaseModel):
        product_id: str
        quantity: int

    @service
    class PlaceOrderService(AsyncUseCase[OrderPlacement, PlacedOrder]):
        async def execute(self, request: OrderPlacement) -> PlacedOrder: ...
    ```
- **Invoke via `__call__`, never `.execute()` directly** — `service(request)`,
  not `service.execute(request)`. `execute` is the method to *implement*;
  `__call__` is the public invocation point (`@final`, so a subclass can't
  even override it and break this by accident).
- Don't add `commons/use_cases/use_case.py` speculatively before a real,
  clean consumer exists — it's a small enough abstraction to introduce the
  moment the first genuinely single-input/single-output service shows up,
  same pull-based spirit as `domain/entities`.
