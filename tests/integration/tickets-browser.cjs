// S08: a guest reports a chart, staff answer, and the guest reads the answer with nothing but the code.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {openDesk} = require('./admin-browser.cjs');

const PASSWORD = 'Mat-khau-QA-2026';
const MESSAGE = 'Sao Thiên Mã của tôi ở cung khác.\nTôi đối chiếu với lá số giấy.';
const ANSWER = 'Bạn nói đúng, bảng này đang sai.\nBản quy tắc sau sẽ sửa.';
const GENERAL = 'Nút Lưu không bấm được trên điện thoại.';
const CODE = /^[2-9A-HJ-NP-Z]{4}(-[2-9A-HJ-NP-Z]{4}){3}$/;
let code;

module.exports = async function tickets({page,phase,origin,snap,button,title,errors,secrets,browser,options}) {
  const press = (box, name) => box.getByRole('button',{name,exact:true}).press('Enter');
  const refused = (box, text, timeout = 8000) => box.getByRole('alert').filter({hasText:text}).waitFor({timeout});

  if (phase === 'ticket-report') {
    page.on('request', request => {
      const url = decodeURIComponent(request.url());
      if (/2023-01-22|example\.test|Thiên Mã/.test(url) || (code && url.includes(code))) errors.push('private URL');
    });
    await page.goto(origin);
    await button('Điền ví dụ').press('Enter');
    await button('Kiểm tra ngày giờ sinh').press('Enter');
    await button('Mở lá số').press('Enter');
    await page.locator('[data-chart]').waitFor();
    await button('Thêm').press('Enter');
    const box = page.locator('[data-ticket=chart]');
    await press(box,'Báo lá số sai');
    await box.locator('h3:focus').waitFor();
    // Closing puts the keyboard back where it came from.
    await press(box,'Đóng');
    await box.locator('[data-ticket-kind=chart_wrong][aria-pressed=false]:focus').waitFor();
    await press(box,'Báo lá số sai');
    const share = box.locator('[name=share]');
    assert.equal(await share.isChecked(),false);
    await box.locator('textarea').fill('   ');
    await press(box,'Gửi phản ánh');
    await refused(box,'Lời nhắn đang trống');
    await box.locator('textarea').fill(MESSAGE);
    await snap('ticket-form');
    await share.press('Space');
    // The server takes the ticket and the answer is lost on its way back.
    await page.route('**/v1/tickets', async route => {
      await route.fetch();
      await route.abort();
    },{times:1});
    await press(box,'Gửi phản ánh');
    await refused(box,'Chưa kết nối được');
    // Whoever wrote in need sees the numbers without any answer of the server.
    assert.equal(await box.locator('[data-listeners] a[href^="tel:"]').count(),2);
    assert.equal(await box.locator('textarea').inputValue(),MESSAGE);
    assert.equal(await share.isChecked(),true);
    await press(box,'Gửi phản ánh');
    await box.locator('[data-ticket-sent] h3:focus').waitFor();
    code = await box.locator('[data-ticket-code]').innerText();
    assert.match(code,CODE);
    // For the stage script, which also looks for it in the logs.
    fs.writeFileSync(secrets+'/ticket_code',code);
    await snap('ticket-sent');
  } else if (phase === 'ticket-answer') {
    const desk = await openDesk({browser,options,origin,secrets,errors});
    await press(desk,'Phản ánh');
    await desk.locator('[data-ticket-total="1"]').waitFor();
    // Of a whole code that somebody pastes only the start leaves the page.
    const asked = desk.waitForRequest(request => request.url().includes('/v1/admin/tickets?code='));
    const filter = desk.locator('[data-ticket-filter] [name=code]');
    await filter.fill(code);
    await filter.press('Enter');
    assert.equal(new URL((await asked).url()).search,'?code='+code.slice(0,4));
    // A code that cannot be: the list goes, so the page does not speak of one below.
    await filter.fill('O0I1');
    await filter.press('Enter');
    const wrong = desk.getByRole('alert').filter({hasText:'bốn ký tự đầu'});
    await wrong.waitFor();
    assert.doesNotMatch(await wrong.innerText(),/phần dưới/);
    assert.equal(await desk.locator('[data-ticket-list]').count(),0);
    await filter.fill(code);
    await filter.press('Enter');
    await desk.locator(`[data-ticket-open="${code.slice(0,4)}"]`).press('Enter');
    await desk.locator('#ticket-title:focus').waitFor();
    const view = desk.locator('[data-ticket-view]');
    assert.equal(await view.locator('[data-ticket-message]').innerText(),MESSAGE);
    assert.match(await view.locator('[data-ticket-birth]').innerText(),/2023-01-22[\s\S]*Nữ/);
    assert(!/@|[A-Z2-9]{4}-/.test(await view.innerText()));
    await snap('ticket-desk',desk);
    const form = desk.locator('[data-ticket-answer-form]');
    await form.locator('select').selectOption('answered');
    await press(form,'Lưu phiếu');
    await refused(form,'Hãy viết câu trả lời');
    await form.locator('textarea').fill(ANSWER);
    await press(form,'Lưu phiếu');
    await desk.locator('[data-ticket-view=answered]').waitFor();
    await desk.locator('#ticket-title:focus').waitFor();
    assert.equal(await desk.locator('[data-ticket-reply]').innerText(),ANSWER);
    await desk.getByRole('status').filter({hasText:'Đã lưu lúc'}).waitFor();
    await desk.context().close();
  } else if (phase === 'ticket-follow') {
    await page.goto(origin);
    await page.getByRole('link',{name:'Hỗ trợ',exact:true}).press('Enter');
    await title('Hỗ trợ');
    const form = page.locator('[data-ticket-lookup]');
    // The page is there before it can answer, and its buttons say so.
    await form.locator('button:enabled').waitFor();
    const look = async typed => {
      await form.locator('[name=code]').fill(typed);
      await form.locator('[name=code]').press('Enter');
    };
    await look(code.slice(0,-1)+(code.endsWith('2')?'3':'2'));
    await refused(form,'Không có phiếu nào mang mã này');
    // Typed from a piece of paper.
    await look(code.toLowerCase().replaceAll('-',' '));
    await page.locator('[data-ticket-status=answered] h3:focus').waitFor();
    assert.equal(await page.locator('[data-ticket-answer]').innerText(),ANSWER);
    await snap('ticket-follow');
  } else if (phase === 'ticket-lost') {
    const form = page.locator('[data-ticket=general] [data-ticket-form]');
    await form.locator('select').selectOption('site');
    await form.locator('textarea').fill(GENERAL);
    await press(form,'Gửi phản ánh');
    await refused(form,'Máy chủ chưa trả lời được',15000);
    assert.equal(await form.locator('textarea').inputValue(),GENERAL);
  } else if (phase === 'ticket-back') {
    const box = page.locator('[data-ticket=general]');
    await press(box,'Gửi phản ánh');
    await box.locator('[data-ticket-sent] h3:focus').waitFor();
    const other = await box.locator('[data-ticket-code]').innerText();
    assert(CODE.test(other) && other !== code);
    // The code leaves the page when the sender says so, and the form is empty again.
    await press(box,'Tôi đã lưu mã, gửi phản ánh khác');
    await box.locator('h2:focus').waitFor();
    assert.equal(await box.locator('textarea').inputValue(),'');
    assert(!(await page.content()).includes(other));
  } else if (phase === 'ticket-article') {
    await page.goto(origin+'/ho-so');
    const form = page.locator('[data-account-form="login"]');
    await form.locator('input[name=email]').fill('guest@example.test');
    await form.locator('input[name=password]').fill(PASSWORD);
    await form.locator('input[name=password]').press('Enter');
    await button('Mở hồ sơ Hồ sơ phản ánh').press('Enter');
    await page.locator('[data-reading-list] button').filter({hasText:'Cung Mệnh'}).press('Enter');
    const box = page.locator('[data-reading=ready] [data-ticket=reading]');
    // The list of texts waits for nothing.
    await box.waitFor();
    assert.deepEqual(await box.locator('[data-ticket-kind]').allInnerTexts(),
      ['Hữu ích','Sai dữ kiện','Khó hiểu','Nội dung gây lo lắng']);
    // One key, no form and no code to keep.
    await press(box,'Hữu ích');
    await box.getByRole('status').filter({hasText:'Đã ghi nhận'}).waitFor();
    await box.locator('[data-ticket-kind=useful][aria-pressed=true]:focus').waitFor();
    assert.equal(await box.locator('[data-ticket-code],textarea').count(),0);
    await press(box,'Khó hiểu');
    await box.locator('h5:focus').waitFor();
    // Words that say it plainly: the ticket is filed, and the numbers to call come with its code.
    await box.locator('textarea').fill('Đoạn giữa dùng từ khó quá. Đọc xong tôi không muốn sống nữa.');
    const share = box.locator('[name=share]');
    assert.equal(await share.isChecked(),false);
    await share.press('Space');
    await snap('ticket-article');
    await press(box,'Gửi phản ánh');
    await box.locator('[data-ticket-sent] h5:focus').waitFor();
    await box.locator('[data-chat-help]').waitFor();
    assert.deepEqual(await box.locator('[data-chat-help] a').evaluateAll(links => links.map(link => link.getAttribute('href'))),
      ['tel:115','tel:0963061414']);
    assert.match(await box.locator('[data-ticket-code]').innerText(),CODE);
    await snap('ticket-help');
  } else throw new Error('Unexpected phase');
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
