use serde::Deserialize;

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct OrderLine {
    pub sku: String,
    pub quantity: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct StoreOrder {
    pub id: String,
    pub store: String,
    pub lines: Vec<OrderLine>,
}

impl StoreOrder {
    pub fn total_units(&self) -> u32 {
        self.lines.iter().map(|line| line.quantity).sum()
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct SiteOrders {
    pub schema_version: String,
    pub site_id: String,
    pub orders: Vec<StoreOrder>,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn deserializes_site_orders_and_sums_units() {
        let json = r#"{
            "schema_version": "1",
            "site_id": "test-mini",
            "orders": [
                {
                    "id": "cmd-000001",
                    "store": "Magasin Lille 01",
                    "lines": [
                        {"sku": "TST-00001", "quantity": 4},
                        {"sku": "TST-00002", "quantity": 7}
                    ]
                }
            ]
        }"#;
        let parsed: SiteOrders = serde_json::from_str(json).expect("valid site orders");
        assert_eq!(parsed.site_id, "test-mini");
        assert_eq!(parsed.orders.len(), 1);
        assert_eq!(parsed.orders[0].id, "cmd-000001");
        assert_eq!(parsed.orders[0].total_units(), 11);
    }
}
