<img src="custom_components/household_shopping/brand/icon.png" alt="" width="64" height="64" align="right">

# Household Shopping

Keep one shared shopping list in Home Assistant and get a separate list for each store before a trip, printed as a receipt or as a notification.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=household-shopping-ha&category=integration)

## Features

- **Share a shopping list.** Assign items and quantities to stores from the dashboard. Items added without a store, such as "Add milk to my shopping list" to Assist, go on the next trip's first receipt.
- **One list per store.** Start a trip from the card or a store tag and add more stores within five minutes. With a receipt printer each store gets its own receipt, loyalty card included; without one, each list arrives as a notification (and in Telegram, if set up).
- **Recover a trip.** Print or send the saved lists again, or undo the trip to restore its items.
- **Optional extras.** Print Brother labels or use Assist and Telegram trip notifications.

![Household Shopping card showing item entry and trip controls with sample stores](docs/shopping-card.jpg)

## Setup

1. Install from Home Assistant Marketplace and restart Home Assistant.
2. Add **Household Shopping** in **Settings → Devices & services** and choose a to-do list. An [Epson receipt printer](https://github.com/vibribbonee/ha-epson-receipt-printer), a [Brother label printer](https://github.com/vibribbonee/ha-brother-label-printer), Assist announcements and Telegram notifications are optional.
3. Add the card to a dashboard. Home Assistant loads it automatically; if you registered `/local/household-shopping-card.js` as a resource before 1.1.0, you can remove that resource and the copied file.

```yaml
type: custom:household-shopping-card
entity: sensor.household_shopping
```

To change the printers, shopping list, or notifications later, choose **Reconfigure** on the integration. Finished trips with every repayment settled are kept for 90 days.

### Stores

A new install starts without stores. Choose **+ Add store** under **Stores** in the card, then give each store:

- an optional **short name**, so `[sm] Milk` in the to-do list or `!shopping sm` in Telegram means that store
- an optional **loyalty card** printed on its receipt: a card number, `qr:CODE`, or `image:cards/store.png` (relative to `/config/www`)
- an optional **NFC tag** that starts a trip there; copy the tag's ID from **Settings → Tags**

Use **Edit** next to a store to change, rename or remove it. Renaming moves its open list items to the new name; removing a store keeps its old receipts and list items. Receipts print Western European letters; the card warns when a name has letters that would print as ?.

Upgrading from 1.2 or older keeps your stores, loyalty cards and tags: the stores that used to be built in become ordinary saved stores you can edit or remove.

### Trips

**Reprint** uses the saved receipt. **Undo whole trip** restores the trip’s items. Check the paper before retrying an interrupted print.

[Tag and Telegram automation example](examples/automation.json) · [Home Assistant actions](custom_components/household_shopping/services.yaml)

## Contributing

Pull requests are welcome. Describe the change and how you tested it.

[MIT license](LICENSE). OpenAI Codex assisted with development, testing, and documentation.
