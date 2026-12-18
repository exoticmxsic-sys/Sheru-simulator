# Google Play Store Complete Upload Kit — SHERU SIMULATOR by X

---

## 1. App Identity & Package Details
- **App Name (<= 30 chars):** `SHERU SIMULATOR by X` (20 chars)
- **Default Language:** English (India) `en-IN` (or Hindi `hi-IN` + English `en-IN`)
- **Package Name:** `com.xllc.sherusimulator`
- **Version Code / Version Name:** `1` / `1.0`
- **Company / Developer Name:** `X LLC`
- **App / Game Type:** Game -> Simulation (or Action-Adventure)
- **Free or Paid:** Free (Contains Ads)

---

## 2. Store Listing Copy (Copy-Paste Ready)

### Short Description (78 / 80 characters)
```text
Explore X City & Sheru Mansion! Supercars, Jets, RAZ Squad & Hindi Voice Story
```

### Full Description (1,680 / 4,000 characters)
```text
Welcome to SHERU SIMULATOR by X — an open-world 3D luxury & action simulator set across the brand-new X City!

Step into the shoes of Sheru, the White & Gold Boss of X City, and explore your private X Mansion, call your squad (RAZ, Hardeep, Hammu, Deep, and Sonak), drive luxury supercars, fly fighter jets, and build your empire from the streets to the penthouse!

🔥 KEY FEATURES IN THIS EDITION:
• X MANSION & FAMILY STORY: Explore X Mansion with Miss Sherni and Sahaj, interact with characters in full Hindi voice dialogues, and park your luxury fleet outside the estate gate.
• RAZ SQUAD & BODYGUARDS: Roll with armed bodyguards, summon RAZ, Hardeep & Hammu for missions, and take over the city with style.
• DEEP GUN HOUSE: Visit Deep Gun House to equip heavy weapons, tactical gear, and defend your turf in X City.
• X CITY AUCTIONS & LIVE SHOWS: Bid on exotic hypercars and golden jets at the X City Grand Auction, watch X News 24 broadcasts, and catch Sonak’s "Malwain" tour posters across downtown!
• SUPERCARS, BIKES & AIRCRAFT: Stunt ramps, highway cruising, heavy trucks, helicopters, and private jets — drive or fly anything across Downtown X Plaza, Desert Outposts, and Coastal Avenues.
• HINDI VOICE & DIALOGUE PACK: Packed with expressive Hindi voice clips for missions, family chats, auctions, squad commands, and street encounters.

Download SHERU SIMULATOR by X now and rule X City on your own terms!

Official Channel: https://youtube.com/@xcraftzhindi
Privacy Policy & Support: https://XSUPREME.world/privacy/
```

---

## 3. Ready-to-Upload Store Graphics (`playstore_assets/`)
1. **App Icon (512 x 512 px PNG):** `playstore_assets/app_icon_512.png`
2. **Feature Graphic (1024 x 500 px PNG):** `playstore_assets/feature_graphic_1024x500.png`
3. **16:9 Phone Screenshots (1920 x 1080 px JPEG):**
   - `playstore_assets/screenshot_1_mansion_gameplay.jpg`
   - `playstore_assets/screenshot_2_supercars_city.jpg`
   - `playstore_assets/screenshot_3_deep_gun_house.jpg`
   - `playstore_assets/screenshot_4_x_city_empire.jpg`
   *(Tip: You can also upload direct phone screenshots captured from Build 7 alongside these 4 highlighted frames — Google Play allows up to 8 phone screenshots!)*

---

## 4. App Content & Policy Declarations (Play Console Checklist)

### A. Privacy Policy URL
- `https://XSUPREME.world/privacy/`
*(Ensure that URL is live and mentions Google AdMob advertising SDK usage before submitting for review.)*

### B. Ads Declaration
- **Contains Ads?** -> **YES** ("My app contains ads")

### C. `app-ads.txt` (Upload to your website root)
Upload `playstore_assets/app-ads.txt` to **`https://XSUPREME.world/app-ads.txt`** with content:
```text
google.com, pub-8638743912680638, DIRECT, f08c47fec0942fa0
```
And set **`https://XSUPREME.world`** as the **Website** in Play Console -> Store Settings so AdMob verifies your app cleanly.

### D. AdMob Production IDs Wired Inside Build 7
- **App ID:** `ca-app-pub-8638743912680638~8419000625`
- **Banner:** `ca-app-pub-8638743912680638/9119030741`
- **Interstitial:** `ca-app-pub-8638743912680638/7805949070`
- **Rewarded Interstitial:** `ca-app-pub-8638743912680638/2208815497`
- **Rewarded:** `ca-app-pub-8638743912680638/7955966193`
- **Native Advanced:** `ca-app-pub-8638743912680638/3435459220`
- **App Open:** `ca-app-pub-8638743912680638/6301295714`

### E. Target Audience & Content Rating (IARC)
- **Target Age Group:** Select **13–15, 16–17, 18 and over** *(Do NOT select under 13 unless configured as Families/Designed for Families, otherwise Play Store rejects standard AdMob + weapon gameplay).*
- **IARC Questionnaire:** Mild/Moderate Fantasy Violence (action weapons/fighting), Mild Language/Humor, Simulated Gambling: No, User Interaction: No, Digital Purchases: No -> typically rates **Teen / PEGI 12+**.

### F. Data Safety Form (Standard Google AdMob SDK Answers)
- **Does your app collect or share any of the required user data types?** -> **Yes**
- **Is all user data collected by your app encrypted in transit?** -> **Yes**
- **Do you provide a way for users to request deletion?** -> Optional (`No` if no user accounts exist, as only AdMob ephemeral device/ad telemetry is processed).
- **Data types collected & shared (by Google Mobile Ads SDK / Firebase):**
  1. **Approximate Location** -> Collected & Shared (Advertising / Analytics)
  2. **App Activity (App interactions, In-game events)** -> Collected & Shared (Analytics / Advertising)
  3. **App Info and Performance (Crash logs, Diagnostics)** -> Collected (Analytics / App Functionality)
  4. **Device or other IDs (Advertising ID)** -> Collected & Shared (Advertising, Analytics, Fraud Prevention)

### G. App Signing & Bundle Upload
- **File to upload in Production / Closed Testing:** `build/sheru-simulator-release.aab`
- On your first upload to a brand-new Play Console app (`com.xllc.sherusimulator`), choose **"Use Google-generated key"** (Play App Signing). Keep the `sheru-simulator-release.aab` upload signature intact!
