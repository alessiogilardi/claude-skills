# DTOs — Request → Model → Response/Entity Round Trip

## The three tiers, and who owns which boundary

- `<app>/api/schemas` (wire format, Interface Adapters ring) — `*Request`/
  `*Response`, touched only by routers and the mappers that serve them. See
  [routers.md](routers.md).
- `<app>/models` (business/domain model, Use Cases ring) — the type every
  service actually receives and returns. Never a wire schema, never a raw DB
  entity.
- `domain/entities` (DB-insertable projection, Entities ring) — the type
  every repository persists and reads back. See
  [naming-conventions.md](naming-conventions.md) for the `Entity` suffix.

## The round trip

Every endpoint that accepts input and eventually reads or writes something
follows the same shape — nothing skips a mapper, and nothing crosses two
tiers in one step:

1. FastAPI validates and parses the incoming `*Request` schema (shape only —
   see [routers.md](routers.md)'s "Validation is two different things").
2. A mapper (`from_request_to_model`) translates the `Request` into the
   internal business model. The router calls this — it never constructs the
   model itself with a bare `ModelClass(**request.model_dump())`, and it
   never hands the raw `Request` schema to the service.
3. The router calls the service with that model. The service's public
   contract is business models in, business models out — see
   [services.md](services.md) and [use-cases.md](use-cases.md) for whether
   that shows up as a plain `@service` method or `AsyncUseCase[T_In, T_Out]`.
4. Inside the service, whenever something needs to be persisted, a mapper
   (`from_model_to_entity`) turns the business model into the
   `domain/entities` shape the repository accepts. The repository itself
   never sees a business model — only entities (see
   [repositories.md](repositories.md)).
5. The service returns a business model — either built directly (a computed
   result) or produced by mapping an entity that came back from a repository
   read (`from_entity_to_model`).
6. Back in the router, a mapper (`from_model_to_response`) translates that
   business model into the `*Response` schema, which is what actually gets
   returned.

```
Request  --[mapper]-->  Model  --[mapper]-->  Entity   (write path)
Response <--[mapper]--  Model  <--[mapper]--  Entity   (read path)
```

The model is always the thing in the middle — a schema is never mapped
directly to an entity, or an entity directly to a schema, even when their
fields happen to match today. They change for different reasons, same
rationale as [routers.md](routers.md)'s `Request`/`Response` never sharing
one class.

## Example

```python
# api/schemas/orders.py
class PlaceOrderRequest(BaseModel):
    product_id: str
    quantity: int

class PlaceOrderResponse(BaseModel):
    order_id: str
    total: Decimal

# models/order_placement.py
class OrderPlacement(BaseModel):
    product_id: str
    quantity: int

# models/placed_order.py
class PlacedOrder(BaseModel):
    order_id: str
    total: Decimal

# mappers/order_mapper.py
def from_request_to_model(request: PlaceOrderRequest) -> OrderPlacement:
    return OrderPlacement(product_id=request.product_id, quantity=request.quantity)

def from_model_to_response(order: PlacedOrder) -> PlaceOrderResponse:
    return PlaceOrderResponse(order_id=order.order_id, total=order.total)

# api/routers/orders.py
@router.post("/orders", response_model=PlaceOrderResponse)
async def place_order(
    request: PlaceOrderRequest, service: Autowired[PlaceOrderService]
) -> PlaceOrderResponse:
    placement = order_mapper.from_request_to_model(request)
    order = await service(placement)
    return order_mapper.from_model_to_response(order)

# services/place_order_service.py
@service
class PlaceOrderService(AsyncUseCase[OrderPlacement, PlacedOrder]):
    products: Autowired[ProductRepository]
    orders: Autowired[OrderRepository]

    async def execute(self, placement: OrderPlacement) -> PlacedOrder:
        product = await self.products.fetch_by_id(placement.product_id)
        # ... business rules (stock, pricing) decide what gets persisted
        entity = order_mapper.from_model_to_entity(placement, unit_price=product.price)
        saved = await self.orders.save(entity)
        return order_mapper.from_entity_to_model(saved)
```

The service never hands `OrderPlacement` to a repository and never returns
an `OrderEntity` — a mapper sits at both edges, so the repository only ever
sees entities and the router only ever sees models.

## When to skip this

This is the canonical shape — the default for a project meant to last.
`SKILL.md`'s "Complexity: what can be dropped" section still allows
collapsing tiers (reusing one Pydantic model across two adjacent tiers, or
letting the entity double as the model) for a small or fast-moving project;
once collapsed, some of the mapper calls above become identity passthroughs
or disappear entirely. Even then, keep the *direction* of the flow (request
→ model → entity, and back) as the mental model — it's what stops a schema
and an entity from ever touching each other directly, no matter how many of
the stops in between are, today, literally the same class.
