<img src="custom_components/household_shopping/brand/icon.png" alt="" width="64" height="64" align="right">

# Household Shopping

One shared shopping list in Home Assistant, split per store. Tap **I'm going** and each store's list arrives as a printed receipt or a notification.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=household-shopping-ha&category=integration)

<img src="docs/shopping-card.jpg" alt="The shopping card with items per store" width="420">

## What you get

- **A list per store**, on top of any Home Assistant to-do list. Add items on the card or by voice ("add milk to my shopping list"). Items without a store go with the first store you visit.
- **Trips.** Start one on the card or by scanning a store's NFC tag, and add more stores within 5 minutes. **Undo** puts everything back on the list.
- **Receipts** with your loyalty card on them, if you have a receipt printer. Without one, lists arrive as notifications.
- **Optional:** opening-date labels for food, spoken announcements and Telegram.

## Setup

1. Install with the button above and restart Home Assistant.
2. **Settings → Devices & services → Add integration → Household Shopping.** Pick your to-do list. Everything else is optional.
3. Add the **Household Shopping** card to a dashboard and add your first store under **Stores**.

Change printers, list or notifications later with **Reconfigure**.

## Stores

Each store can have:

- a **short name**: `[sm] Milk` in the to-do list puts milk on that store's list
- a **loyalty card**: a number, `qr:CODE`, or `image:cards/store.png` (from `/config/www`)
- an **NFC tag** that starts a trip there (the ID is under **Settings → Tags**)

Renaming a store moves its items along. Receipts print Western European letters.

## Works with

- [Epson receipt printer](https://github.com/vibribbonee/ha-epson-receipt-printer)
- [Brother label printer](https://github.com/vibribbonee/ha-brother-label-printer)
- [Tag and Telegram automation example](examples/automation.json)

Upgrading from before 1.1? Remove the old `/local/household-shopping-card.js` resource.

## License

[MIT](LICENSE)
