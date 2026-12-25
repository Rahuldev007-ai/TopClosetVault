# TopClosetVault — Database Diagram

```mermaid
erDiagram
    USER ||--o{ ADDRESS : has
    USER ||--o{ WISHLIST_ITEM : saves
    USER ||--o| CART : owns
    USER ||--o{ ORDER : places
    USER ||--o{ CONSIGNMENT_ITEM : submits
    USER ||--o{ SELLER_EARNING : earns

    CATEGORY ||--o{ PRODUCT : groups
    BRAND ||--o{ PRODUCT : labels
    PRODUCT ||--o{ PRODUCT_IMAGE : has
    PRODUCT ||--o{ WISHLIST_ITEM : saved_in
    PRODUCT ||--o{ CART_ITEM : in_cart
    PRODUCT ||--o{ ORDER_ITEM : snapshot_of

    CART ||--o{ CART_ITEM : contains
    ORDER ||--o{ ORDER_ITEM : contains
    ORDER ||--o{ PAYMENT : tracks
    ORDER ||--o| ORDER_SHIPMENT : shipped_by
    ORDER_SHIPMENT ||--o{ ORDER_SHIPMENT_HISTORY : logs

    CONSIGNMENT_ITEM ||--o{ CONSIGNMENT_PHOTO : has
    CONSIGNMENT_ITEM ||--o{ CONSIGNMENT_STATUS_HISTORY : logs
    CONSIGNMENT_ITEM ||--o| AUTHENTICITY_CHECK : checked_by
    CONSIGNMENT_ITEM ||--o| VALUATION_OFFER : offered_by
    CONSIGNMENT_ITEM ||--o| PRODUCT : listed_as
    CONSIGNMENT_ITEM ||--o| SELLER_EARNING : generates
    CONSIGNMENT_ITEM ||--o{ CONSIGNMENT_SHIPMENT : ships_via
```
