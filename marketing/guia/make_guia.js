// Turns guia.html into guia_tv_trexbites.pdf (A5).  node marketing/guia/make_guia.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.join(__dirname, 'guia.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({ path: path.join(__dirname, 'guia_tv_trexbites.pdf'), format: 'A5', printBackground: true,
                   preferCSSPageSize: true });


  await browser.close();
})();
