// S09: a guest buys in the browser, staff open the shop and look after money that went astray.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {openDesk} = require('./admin-browser.cjs');

const PASSWORD = 'Mat-khau-QA-2026', CHART = 'Hồ sơ mua hàng';
const CODE = /^TVA[2-9A-HJ-NP-Z]{8}$/;
let pay, chart;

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
  /** What the server offers. An address that leaves nothing open leads straight here. Nothing is ordered yet. */
  const offer = async () => {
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
    // One palace, with an empty purse: the offer names the palace and the chart, what is missing and the way to fill it.
    await shelf.locator('[data-locked=quan_loc] a').press('Enter');
    await offer();
    const bill = await page.locator('.shop-bill').innerText();
    assert(bill.includes(CHART) && bill.includes('Cung Quan Lộc'),bill);
    assert.equal(await page.locator('[data-buy-confirm]').count(),0);
    chart = new URL(page.url()).searchParams.get('ho-so');
    const short = page.locator('[data-quote-short="15"] [data-quote-top-up]');
    await snap('shop-short');
    await short.press('Enter');
    await offer();
    assert.match(await page.locator('[data-quote-next]').innerText(),/chỉ cộng xu vào ví.*mở Cung Quan Lộc/);
    await page.locator('[data-buy-back]').press('Enter');
    // Who came to fill the purse sees the packs and nothing else.
    await page.locator('[data-buy-top-up] h2:focus').waitFor();
    assert.deepEqual(await page.locator('[data-pack]').evaluateAll(all => all.map(one => one.dataset.pack)),['nap_nho','nap_vua','nap_lon']);
    assert.equal(await page.locator('input[name=product]').count(),0);
    await snap('shop-packs');
    await page.locator('[data-pack=nap_vua]').press('Enter');
    await offer();
    assert.match(new URL(page.url()).search,/goi=nap_vua.*phan=quan_loc.*tiep=mot_phan/);
    // The way back leads over the palace to the chart, and no order was made on the way.
    await page.goBack();
    await page.locator('[data-quote-short="15"]').waitFor();
    // Another chart knows nothing of the palace somebody chose for this one.
    await page.locator('[data-buy-back]').press('Enter');
    await page.locator('[data-buy=choose] select[name=section]').waitFor();
    assert.equal(await page.locator('select[name=section]').inputValue(),'quan_loc');
    await page.goto(origin+'/mua?goi=mot_phan&phan=quan_loc&ho-so=11111111-2222-4333-8444-555555555555');
    await refused(page,'Không còn thấy lá số này');
    await page.goto(origin+'/ho-so');
    await button('Mở hồ sơ '+CHART).press('Enter');
    await link(shelf,'Mở trọn lá số');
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
    // On a telephone the whole code and the button that keeps it are there before anything is scrolled.
    const big = page.viewportSize();
    await page.setViewportSize({width:390,height:844});
    await page.evaluate(() => scrollTo(0,0));
    const seen = await page.evaluate(() => ['[data-pay-code]','[data-save-code]','[data-pay-field]'].map(one => {
      const at = document.querySelector(one).getBoundingClientRect();
      return {top:at.top,bottom:at.bottom,right:at.right};
    }));
    assert(seen[0].bottom <= seen[1].top && seen[1].bottom <= 844 && seen[1].bottom <= seen[2].top,JSON.stringify(seen));
    assert(seen.every(one => one.right <= 390),JSON.stringify(seen));
    // The picture that is kept holds the very modules the server sent, and a white border of four around them.
    const sent = await page.evaluate(async id => (await (await fetch('/v1/orders/'+id)).json()).payment.qr,page.url().split('/').pop());
    const [kept] = await Promise.all([page.waitForEvent('download'),page.locator('[data-save-code]').press('Enter')]);
    assert.equal(kept.suggestedFilename(),`ma-qr-${pay}.png`);
    await page.getByRole('status').filter({hasText:'đang lưu ảnh mã QR'}).waitFor();
    const lab = await browser.newContext(), sheet = await lab.newPage();
    const drawn = await sheet.evaluate(async ({data,count}) => {
      const image = new Image();
      image.src = 'data:image/png;base64,'+data;
      await image.decode();
      const canvas = document.createElement('canvas'), size = image.width, step = size/(count+8);
      canvas.width = canvas.height = size;
      const pen = canvas.getContext('2d');
      pen.drawImage(image,0,0);
      const {data:dots} = pen.getImageData(0,0,size,size);
      // Every dot of a module has the same colour, so a module is never half one and half the other.
      return {size,square:image.height === size,rows:Array.from({length:count+8},(_,y) => Array.from({length:count+8},(_,x) => {
        const found = new Set();
        for (let j = y*step; j < (y+1)*step; j++) for (let i = x*step; i < (x+1)*step; i++) found.add(dots.slice((j*size+i)*4,(j*size+i)*4+4).join());
        return found.size !== 1 ? '?' : found.has('0,0,0,255') ? '1' : found.has('255,255,255,255') ? '0' : '?';
      }).join(''))};
    },{data:fs.readFileSync(await kept.path()).toString('base64'),count:sent.length});
    await lab.close();
    const blank = '0'.repeat(sent.length+8);
    assert(drawn.square && drawn.size >= 300,String(drawn.size));
    assert.deepEqual(drawn.rows,[...Array(4).fill(blank),...sent.map(row => '0000'+row+'0000'),...Array(4).fill(blank)]);
    // Where the browser keeps the clipboard shut, the words are marked and the page says what to do.
    await page.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error('shut')); });
    await page.getByRole('button',{name:/^Chép nội dung/i}).press('Enter');
    await page.getByRole('status').filter({hasText:'Chữ đã được bôi đen'}).waitFor();
    assert.equal(await page.evaluate(() => String(getSelection()).trim()),pay);
    await snap('shop-pay-small');
    await page.setViewportSize(big);
    // Asking again is only asking. The order waits on.
    await page.locator('[data-order-check]').press('Enter');
    await page.getByRole('status').filter({hasText:'Đơn này chưa được trả'}).waitFor();
    // Going back never stands on a button that orders.
    await page.goBack();
    assert.equal(await page.locator('[data-buy-confirm]').count(),0);
    await page.goForward();
    await order('waiting').waitFor();
    // Loading the page again finds the same order, and so does the list.
    await page.goto(origin+'/don-hang');
    await page.locator('[data-orders="1"] [data-order-open]').press('Enter');
    await order('waiting').waitFor();
    assert.equal(await page.locator('[data-order-code]').innerText(),pay);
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
    assert(await page.getByRole('link',{name:'Nạp xu',exact:true}).isVisible());
    await page.locator('[data-packs] [data-pack=nap_vua]').press('Enter');
    await offer();
    // The same top-up, this time in the middle of opening a palace.
    await page.goto(`${origin}/mua?goi=nap_vua&tiep=mot_phan&ho-so=${chart}&phan=quan_loc`);
    await offer();
    // Two taps in one breath are one order. The list counts them later.
    await page.locator('[data-buy-confirm]').evaluate(one => { one.click(); one.click(); });
    await order('waiting').waitFor();
    await page.reload();
    await order('waiting').waitFor();
    assert.match(await page.locator('[data-order-wish]').innerText(),/mở Cung Quan Lộc/);
    assert.equal(await page.locator('[data-order-next]').count(),0);
  } else if (phase === 'shop-wallet') {
    await order('paid').waitFor({timeout:15000});
    await snap('shop-topped-up');
    // Back to what the money was for. It is open already, so the page leads to reading it and sells nothing twice.
    await link(page,'Tiếp tục mở Cung Quan Lộc');
    await refused(page,'đều đã mở cho lá số này');
    assert.equal(await page.locator('[data-buy-confirm]').count(),0);
    assert.match(await page.getByRole('link',{name:/^Đọc/}).first().getAttribute('href'),new RegExp(`ho-so=${chart}`));
    await page.goBack();
    await order('paid').waitFor();
    await page.locator('[data-order-done]').getByRole('link',{name:'Xem ví xu',exact:true}).press('Enter');
    await page.locator('[data-balance="105"]').waitFor();
    await link(page,'Mua thêm câu hỏi');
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
  } else if (phase === 'shop-again') {
    // What went back can be bought again from its palace: one tap to the offer, one to pay from the purse.
    await page.goto(`${origin}/ho-so?ho-so=${chart}&phan=quan_loc`);
    await page.locator('[data-reading-step=locked] #reading-heading:focus').filter({hasText:'Cung Quan Lộc'}).waitFor();
    await snap('shop-locked');
    await page.locator('[data-reading-buy=quan_loc]').press('Enter');
    await offer();
    assert.equal(await page.locator('[data-balance-before]').innerText(),'94 xu');
    assert.equal(await page.locator('[data-balance-after]').innerText(),'79 xu');
    await confirm();
    await order('paid').waitFor();
    const next = page.locator('[data-order-next]');
    assert.equal(await next.innerText(),'Đọc Cung Quan Lộc');
    assert.equal(new URL(await next.getAttribute('href'),origin).search,`?ho-so=${chart}&phan=quan_loc`);
    await snap('shop-opened');
    // Paying leads to that palace and no further. Nothing is written before somebody asks for it.
    await next.press('Enter');
    await page.locator('[data-reading-step=write] #reading-heading:focus').filter({hasText:'Cung Quan Lộc'}).waitFor();
    await page.locator('[data-reading-write=quan_loc]').waitFor();
    // Pressed again from an old address, it is open already and costs nothing.
    await page.goto(origin+'/gio');
    await page.locator('[data-basket=choose] [data-basket-total]').waitFor();
    assert.equal(await page.locator('[data-basket-total]').getAttribute('data-basket-total'),'0');
  } else if (phase === 'shop-ready') {
    await page.goto(origin+'/mua?goi=nap_nho');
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
