// S06 staff area. The stage script created synthetic accounts and granted the roles over the API.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {createHmac} = require('node:crypto');

const PASSWORD = 'Mat-khau-QA-2026', VERSION = 'sach-thu-01';

function base32(text) {
  const bits = [...text].map(c => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5,'0')).join('');
  return Buffer.from(bits.match(/.{8}/g).map(byte => parseInt(byte,2)));
}
// The next step is still accepted, and differs from the one the stage script may have used.
function code(secret, ahead = 1) {
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now()/30000) + ahead));
  const mac = createHmac('sha1',base32(secret)).update(step).digest();
  const at = mac[19] & 15;
  return String((mac.readUInt32BE(at) & 0x7fffffff) % 1000000).padStart(6,'0');
}

module.exports = async function admin({page,phase,origin,snap,button,title,secrets}) {
  const reply = (method, path) => page.waitForResponse(r =>
    r.request().method() === method && new URL(r.url()).pathname.endsWith(path));
  const card = name => page.getByRole('region',{name,exact:true});
  const tabs = () => page.locator('.admin-tabs button').allInnerTexts();
  const open = async () => {
    await button('Xem '+VERSION).press('Enter');
    await card('Chi tiết thay đổi').getByRole('heading',{name:VERSION}).waitFor();
  };

  async function signIn(name) {
    await page.goto(origin+'/quan-tri');
    await title('Quản trị');
    const form = page.locator('[data-account-form="login"]');
    await form.locator('input[name=email]').fill(name+'@example.test');
    await form.locator('input[name=password]').fill(PASSWORD);
    await page.keyboard.press('Enter');
    await page.locator('[data-admin-roles]').waitFor();
  }
  async function enrol(shot) {
    const password = page.locator('[data-admin-enrol] input[name=password]');
    await password.fill('Sai-mat-khau-QA-0000');
    await password.press('Enter');
    await page.getByRole('alert').filter({hasText:'Mật khẩu chưa đúng.'}).waitFor();
    if (shot) await snap('admin-enrol');
    await password.fill(PASSWORD);
    await password.press('Enter');
    const secret = await page.locator('[data-admin-secret]').getAttribute('data-admin-secret');
    const input = page.locator('[data-admin-code] input');
    await input.fill(code(secret,-5));
    await input.press('Enter');
    await page.getByRole('alert').filter({hasText:'Mã chưa đúng'}).waitFor();
    await input.fill(code(secret));
    await input.press('Enter');
    await page.locator('.admin-tabs').waitFor();
    assert(!(await page.content()).includes(secret));
  }
  async function signOut() {
    await button('Đăng xuất').press('Enter');
    await title('Đăng nhập');
    assert.equal(await page.locator('[data-admin-roles]').count(),0);
  }

  if (phase === 'admin-draft') {
    await signIn('editor');
    await enrol(true);
    assert.deepEqual(await tabs(),['Quy tắc','Kho tri thức','AI','Phản ánh']);
    await page.locator('[data-admin-unverified]').waitFor();
    assert.equal(await page.locator('[data-admin-rollback]').count(),0);
    await button('Soạn thay đổi mới').press('Enter');
    const draft = card('Soạn thay đổi');
    const row = draft.locator('[data-admin-add-row] select[name=row]');
    await row.selectOption('Nhâm');
    await row.press('Tab');
    await page.keyboard.press('Enter');
    const cells = draft.getByRole('group',{name:'Tứ Hóa Nhâm'}).locator('select');
    assert.equal(await cells.count(),4);
    assert.equal(await cells.nth(2).inputValue(),'Thiên Phủ');
    await cells.nth(2).selectOption('Tả Phù');
    await draft.locator('input[name=version]').fill(VERSION);
    await draft.locator('input[name=source]').fill('Dữ liệu thử, không phải sách');
    await snap('admin-draft');
    // Looking at a book in another tab must keep the draft.
    for (const hidden of [true,false]) await page.evaluate(value => {
      Object.defineProperty(document,'hidden',{value,configurable:true});
      document.dispatchEvent(new Event('visibilitychange'));
    },hidden);
    await cells.nth(2).waitFor();
    // So must a code that ran out while writing. Only the three replies about the code are faked.
    const once = (path, status, json) => page.route('**'+path, route => route.fulfill({status,json}),{times:1});
    await once('/v1/admin/releases',403,{code:'MFA_REQUIRED',request_id:'00000000-0000-4000-8000-000000000000'});
    await once('/v1/admin/me',200,{email:'editor@example.test',roles:['editor'],mfa:'required',permissions:[]});
    await once('/v1/admin/mfa',200,{ok:true});
    await draft.locator('input[name=source]').press('Enter');
    await title('Nhập mã một lần');
    assert.equal(await cells.nth(2).isVisible(),false);
    await page.locator('[data-admin-code] input').fill('000000');
    await page.keyboard.press('Enter');
    await cells.nth(2).waitFor();
    assert.equal(await cells.nth(2).inputValue(),'Tả Phù');
    assert.equal(await draft.locator('input[name=version]').inputValue(),VERSION);
    const created = reply('POST','/v1/admin/releases');
    await draft.locator('input[name=source]').press('Enter');
    assert.equal((await created).status(),201);
    // The real worker runs the samples. The page follows without a reload.
    const view = card('Chi tiết thay đổi');
    await view.locator('[data-admin-check=passed]').waitFor({timeout:40000});
    assert.match(await view.locator('[data-admin-check]').innerText(),/Đã chạy 240\/240 mẫu.*Không mẫu nào có đáp án từ sách/s);
    const change = view.locator('[data-admin-changes] tbody tr');
    assert.equal(await change.count(),1);
    assert.match(await change.innerText(),/Khoa Thiên Phủ[\s\S]*Khoa Tả Phù/);
    // An editor sees no publishing control at all.
    assert.equal(await page.locator('[data-admin-publish]').count(),0);
    await page.locator('[data-admin-releases] li[data-state=checked]').waitFor();
    await signOut();
  } else if (phase === 'admin-publish') {
    await signIn('boss');
    const secret = fs.readFileSync(secrets+'/boss_totp','ascii');
    await title('Nhập mã một lần');
    await page.locator('[data-admin-code] input').fill(code(secret));
    await page.keyboard.press('Enter');
    await page.locator('.admin-tabs').waitFor();
    assert.deepEqual(await tabs(),['Quy tắc','Kho tri thức','AI','Phản ánh','Bán hàng','Vận hành','Yêu cầu xóa','Nhân sự','Nhật ký']);
    await open();
    const form = page.locator('[data-admin-publish]');
    assert.match(await page.locator('[data-admin-release=checked]').innerText(),/Đạt kiểm tra tự động/);
    await snap('admin-ready');
    // A trial share first, then everybody.
    for (const [percent,state] of [['10','candidate'],['100','stable']]) {
      await form.locator('select').selectOption(percent);
      await form.locator('input').fill('Phát hành thử '+percent);
      const sent = reply('POST','/publish');
      await form.locator('input').press('Enter');
      assert.equal((await sent).status(),200);
      await page.locator(`[data-admin-release=${state}]`).waitFor();
      await page.locator(`[data-admin-releases] li[data-state=${state}]`).waitFor();
    }
    await page.locator(`[data-admin-stable="${VERSION}"]`).waitFor();
    await snap('admin-published');
  } else if (phase === 'admin-rollback') {
    const box = page.locator('[data-admin-rollback]');
    await box.locator('summary').press('Enter');
    await box.locator('input').fill('Quay lui thử');
    const sent = reply('POST','/rollback');
    await box.locator('input').press('Enter');
    assert.equal((await sent).status(),200);
    await page.locator(`[data-admin-stable]:not([data-admin-stable="${VERSION}"])`).waitFor();
    await page.locator('[data-admin-releases] li[data-state=retired]').waitFor();
  } else if (phase === 'admin-operations') {
    await button('Vận hành').press('Enter');
    await page.locator('[data-admin-alerts]').waitFor();
    assert.equal(await page.locator('[data-admin-run=ok]').count(),3);
    // The chart reads by keyboard and the table holds the same number.
    const plot = page.locator('[data-field=requests] .admin-plot');
    await plot.focus();
    await page.keyboard.press('ArrowLeft');
    const shown = await plot.locator('.admin-tip strong').innerText();
    await page.getByText('Bảng số liệu theo ngày').press('Enter');
    const today = page.getByRole('region',{name:'Số liệu theo ngày'}).locator('tbody tr').first();
    assert.equal(await today.locator('td').first().innerText(),shown);
    assert.notEqual(shown,'0');
    await snap('admin-operations');
    await button('Nhân sự').press('Enter');
    await page.locator('[data-admin-staff] li').nth(1).waitFor();
    assert.equal(await page.locator('[data-admin-staff] li').count(),2);
    await snap('admin-staff');
    // Changing one's own roles is refused with an explanation.
    await button('Sửa vai trò của boss@example.test').press('Enter');
    await page.locator('[data-admin-roles-form] input[name=reason]').fill('Tự đổi');
    await page.keyboard.press('Enter');
    await page.getByRole('alert').filter({hasText:'chính mình'}).waitFor();
    await button('Nhật ký').press('Enter');
    await page.locator('[data-admin-audit] tr[data-action="release.rollback"]').waitFor();
    await snap('admin-audit');
    await button('Yêu cầu xóa').press('Enter');
    await page.locator('[data-admin-deletion] input').fill('00000000-0000-4000-8000-000000000000');
    await page.keyboard.press('Enter');
    await page.getByRole('alert').filter({hasText:'Không tìm thấy.'}).waitFor();
    await signOut();
  } else throw new Error('Unexpected phase');
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
module.exports.totp = code;

/** The staff area in a window of its own, so nobody has to sign out between the phases. */
module.exports.openDesk = async ({browser,options,origin,secrets,errors,who='boss'}) => {
  const desk = await (await browser.newContext(options)).newPage();
  desk.setDefaultTimeout(8000);
  desk.on('pageerror', () => errors.push('staff page error'));
  await desk.goto(origin+'/quan-tri');
  const form = desk.locator('[data-account-form="login"]');
  await form.locator('input[name=email]').fill(who+'@example.test');
  await form.locator('input[name=password]').fill(PASSWORD);
  await form.locator('input[name=password]').press('Enter');
  const input = desk.locator('[data-admin-code] input');
  await input.fill(code(fs.readFileSync(`${secrets}/${who}_totp`,'ascii')));
  await input.press('Enter');
  await desk.locator('.admin-tabs').waitFor();
  return desk;
};
