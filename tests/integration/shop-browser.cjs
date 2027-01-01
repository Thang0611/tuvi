// S09: a guest buys in the browser, staff open the shop and look after money that went astray.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {openDesk} = require('./admin-browser.cjs');

const PASSWORD = 'Mat-khau-QA-2026', CHART = 'Hồ sơ mua hàng';
const CODE = /^TVA[2-9A-HJ-NP-Z]{8}$/;
let pay;

module.exports = async function shop({page,phase,origin,snap,button,errors,secrets,browser,options}) {
  const press = (box, name) => box.getByRole('button',{name,exact:true}).press('Enter');
  const refused = (box, text, timeout = 8000) => box.getByRole('alert').filter({hasText:text}).waitFor({timeout});
  const desk = async who => {
    const view = await openDesk({browser,options,origin,secrets,errors,who});
    await press(view,'Bán hàng');
    await view.locator('[data-sales=on] [data-sales-test]').waitFor();
    return view;
  };

  const link = (box, name) => box.getByRole('link',{name,exact:true}).press('Enter');
  /** From the choice to what the server offers. Nothing is ordered yet. */
  const offer = async () => {
    await button('Xem báo giá').press('Enter');
    await page.locator('#confirm-title:focus').waitFor();
    await page.locator('[data-quote=live]').waitFor();
  };
  const confirm = () => page.locator('[data-buy-confirm]').press('Enter');
  const order = state => page.locator(`[data-order=${state}]`);

  if (phase === 'shop-open') {
    const staff = await desk('boss');
    const box = staff.locator('[data-sales-mode=off]');
    await box.waitFor();
    await box.locator('[data-sales-switch] summary').press('Enter');
    await box.locator('input[value=open]').press('Space');
    await box.locator('[name=reason]').fill('Bộ thử S09');
    // Enter asks once more, and only the button behind the question opens the shop.
    await box.locator('[name=reason]').press('Enter');
    await box.locator('[data-sales-confirm] p:focus').waitFor();
    await box.locator('[name=reason]').press('Enter');
    assert.equal(await staff.locator('[data-sales-mode=off]').count(),1);
    await press(box,'Đúng, mở bán');
    await staff.locator('[data-sales-mode=open]').waitFor();
    // An administrator sets prices and never touches money.
    await staff.locator('[data-sales-prices]').waitFor();
    await snap('shop-staff',staff);
    await staff.context().close();
  } else if (phase === 'shop-desk') {
    const code = fs.readFileSync(secrets+'/pay_code','ascii');
    const staff = await desk('editor');
    await press(staff,'Xem khoản chưa rõ');
    const line = staff.locator('[data-transfer=unknown]');
    await line.waitFor();
    assert.match(await line.locator('[data-sales-content]').innerText(),/chuyen tien/);
    await line.locator('[data-transfer-open]').press('Enter');
    await staff.locator('#transfer-title:focus').waitFor();
    const view = staff.locator('[data-transfer-view]');
    const settle = view.locator('[data-sales-action=settle]');
    await settle.locator('[name=code]').fill('TVA22222222');
    await settle.locator('[name=reason]').fill('Khách gửi biên lai');
    await settle.locator('[name=reason]').press('Enter');
    await view.getByRole('alert').waitFor();
    // As somebody would write it down from the phone.
    await settle.locator('[name=code]').fill(code.slice(0,3).toLowerCase()+' '+code.slice(3));
    await snap('shop-unknown',staff);
    await settle.locator('[name=reason]').press('Enter');
    await staff.locator('[data-transfer-view=paid]').waitFor();
    // What the bank wrote is gone from the page once it is known whose money it was.
    await staff.locator('[data-sales-content]').waitFor({state:'detached'});
    const refund = view.locator('[data-sales-action=refund]');
    await refund.locator('summary').press('Enter');
    await refund.locator('[name=reason]').fill('Khách đổi ý');
    await refund.locator('[name=reason]').press('Enter');
    await staff.locator('[data-transfer-view=refunding] [data-sales-refund=waiting]').waitFor();
    assert.match(await staff.locator('[data-sales-copy=code]').innerText(),/^TVR[2-9A-HJ-NP-Z]{8}$/);
    assert.equal(await staff.locator('[data-sales-copy=amount]').innerText(),'50.000đ');
    await snap('shop-refund',staff);
    await staff.context().close();
  } else if (phase === 'shop-buy') {
    page.on('request', request => {
      const url = decodeURIComponent(request.url());
      if (/2023-|example\.test|Mat-khau|Hồ sơ/.test(url) || (pay && url.includes(pay))) errors.push('private URL');
    });
    // Prices are for everybody, before any account.
    await page.goto(origin+'/bang-gia');
    await page.locator('[data-shop=open]').waitFor();
    await page.locator('[data-shop-test]').first().waitFor();
    await snap('shop-prices');
    // The first page names what there is and what it costs, in the numbers of the shop.
    const price = await page.locator('.shop-whole .shop-price strong').innerText();
    await page.goto(origin);
    const offers = page.locator('[data-home-offers=open]');
    await offers.locator('[data-shop-test]').waitFor();
    assert.equal(await offers.locator('[data-offer]').count(),5);
    assert.equal(await offers.locator('[data-offer=tron_la_so] strong').innerText(),price);
    await snap('home-offers');
    await page.goto(origin+'/ho-so');
    const form = page.locator('[data-account-form="login"]');
    await form.locator('input[name=email]').fill('guest@example.test');
    await form.locator('input[name=password]').fill(PASSWORD);
    await form.locator('input[name=password]').press('Enter');
    await button('Mở hồ sơ '+CHART).press('Enter');
    const shelf = page.locator('[data-shelf]');
    await shelf.locator('[data-locked=menh]').waitFor();
    await page.locator('[data-reading-locked]').waitFor();
    await snap('shop-shelf');
    await link(shelf,'Mở trọn lá số');
    await page.locator('[data-buy=choose] [data-buy-parts]').waitFor();
    await offer();
    assert.equal(await page.locator('[data-quote-chart]').innerText(),CHART);
    await snap('shop-quote');
    // The server takes the order and the answer is lost on its way back.
    await page.route('**/v1/orders', async route => {
      await route.fetch();
      await route.abort();
    },{times:1});
    await confirm();
    await refused(page,'Chưa kết nối được');
    await confirm();
    await order('waiting').waitFor();
    assert.match(new URL(page.url()).pathname,/^\/don-hang\/[0-9a-f-]{36}$/);
    const fields = await page.locator('[data-pay-field]').evaluateAll(all => all.map(one => one.dataset.payField));
    pay = fields.find(value => CODE.test(value));
    assert.equal(await page.locator('[data-order-code]').innerText(),pay);
    assert(pay && fields.includes('0000000001'), 'The page has to show the account and the code');
    await page.locator('[data-pay-code] path').waitFor();
    await snap('shop-pay');
    // Asking again is only asking. The order waits on.
    await page.locator('[data-order-check]').press('Enter');
    await page.getByRole('status').filter({hasText:'Đơn này chưa được trả'}).waitFor();
    // Going back never stands on a button that orders.
    await page.goBack();
    assert.equal(await page.locator('[data-buy-confirm]').count(),0);
    await page.goForward();
    await order('waiting').waitFor();
  } else if (phase === 'shop-paid') {
    // Nobody touches the page. It asks by itself.
    await order('paid').waitFor({timeout:15000});
    await page.locator('[data-order-done]').waitFor();
    assert.equal(await page.locator('[data-received]').count(),1);
    // Somebody who asks about it later still has the code to name.
    assert.equal(await page.locator('[data-order-code]').innerText(),pay);
    await snap('shop-paid');
    await link(page,'Mở lá số '+CHART);
    await page.locator('#profile-title:focus').waitFor();
    const form = page.locator('[data-reading-ask]');
    await form.locator('select').selectOption('menh');
    await form.locator('button[type=submit]').press('Enter');
    await page.locator('#reading-heading:focus').waitFor();
    await page.locator('[data-reading=ready]').waitFor({timeout:30000});
    await snap('shop-article');
  } else if (phase === 'shop-top-up') {
    await page.goto(origin+'/vi-xu');
    await page.locator('[data-balance="0"]').waitFor();
    await link(page,'Nạp xu');
    await page.locator('input[name=product][value=nap_vua]').press('Space');
    await offer();
    await confirm();
    await order('waiting').waitFor();
  } else if (phase === 'shop-wallet') {
    await order('paid').waitFor({timeout:15000});
    await page.locator('[data-order-done]').getByRole('link',{name:'Xem ví xu',exact:true}).press('Enter');
    await page.locator('[data-balance="105"]').waitFor();
    await link(page,'Mua thêm câu hỏi');
    await page.locator('[data-buy=choose]').waitFor();
    await offer();
    assert.equal(await page.locator('[data-balance-after]').innerText(),'85 xu');
    await confirm();
    await order('paid').waitFor();
    await page.goto(origin+'/vi-xu');
    await page.locator('[data-balance="85"]').waitFor();
    await page.locator('[data-questions="10"]').waitFor();
    assert.deepEqual(await page.locator('[data-entry]').evaluateAll(all => all.map(one => one.dataset.entry)),
      ['spent','topped_up']);
    await snap('shop-wallet');
  } else if (phase === 'shop-return') {
    await page.goto(origin+'/don-hang');
    await page.locator('[data-orders="3"]').waitFor();
    await snap('shop-orders');
    await link(page,'Trọn lá số');
    await order('paid').waitFor();
    const grants = page.locator('[data-grants]');
    // What has its article stays. The other section goes back, after one more question.
    assert.equal(await grants.getByRole('button',{name:/^Trả lại Cung Mệnh/}).count(),0);
    await grants.getByRole('button',{name:/^Trả lại Cung Quan Lộc/}).press('Enter');
    const sure = grants.locator('[data-return-confirm]');
    await sure.locator('h4:focus').waitFor();
    assert.match(await sure.innerText(),/cùng 2 câu hỏi kèm theo/);
    await snap('shop-return');
    await sure.locator('button.primary').press('Enter');
    await grants.locator('#grants-title:focus').waitFor();
    await grants.getByRole('status').filter({hasText:'hiện có 94 xu'}).waitFor();
    await grants.locator('[data-grant=returned]').first().waitFor();
  } else if (phase === 'shop-ready') {
    await page.goto(origin+'/mua?goi=nap_nho');
    await page.locator('[data-buy=choose]').waitFor();
    await offer();
  } else if (phase === 'shop-lost') {
    await confirm();
    await refused(page,'Máy chủ chưa trả lời được',15000);
    await page.locator('[data-quote=live]').waitFor();
  } else if (phase === 'shop-back') {
    await confirm();
    await order('waiting').waitFor();
    await page.locator('[data-order-cancel]').press('Enter');
    await order('canceled').waitFor();
  } else throw new Error('Unexpected phase');
  // The guest has opened nothing yet while staff open the shop.
  if (page.url() !== 'about:blank')
    assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
