// S05 account screen. The stage script has already registered and verified this synthetic account,
// granted profile storage and deleted its only profile through the API.
const assert = require('node:assert/strict');

const EMAIL = 'primary@example.test', PASSWORD = 'Mat-khau-QA-2026';

module.exports = async function account({page,phase,origin,snap,button,title,errors}) {
  if (phase !== 'account-ui') throw new Error('Unexpected phase');
  const writes = [];
  page.on('request', request => {
    const url = new URL(request.url());
    if (/example\.test|Mat-khau/.test(decodeURIComponent(request.url()))) errors.push('private URL');
    if (request.method() !== 'GET') writes.push(request.method()+' '+url.pathname);
  });
  const form = page.locator('[data-account-form="login"]');
  const email = form.locator('input[name=email]');
  const password = form.locator('input[name=password]');
  const area = page.locator('[data-account-private]');
  const consent = purpose => page.locator('[data-account-consent="'+purpose+'"]');
  const session = async () => (await page.context().cookies(origin+'/v1/me')).filter(c => c.name === 'tuvi_session');
  const reply = (method, path) => page.waitForResponse(r =>
    r.request().method() === method && new URL(r.url()).pathname === path);

  await page.goto(origin+'/ho-so');
  await title('Lá số của tôi');
  await title('Đăng nhập');
  assert.equal(await area.count(),0);
  assert.deepEqual(await session(),[]);
  await snap('account-login');

  // Keyboard only: a wrong password is refused, leaves no session and returns focus to the message.
  await email.focus();
  await page.keyboard.type(EMAIL);
  await page.keyboard.press('Tab');
  assert(await password.evaluate(e => e === document.activeElement && getComputedStyle(e).outlineStyle !== 'none'));
  await page.keyboard.type('Sai-mat-khau-QA-0000');
  let answer = reply('POST','/v1/sessions');
  await page.keyboard.press('Enter');
  assert.equal((await answer).status(),401);
  const refused = form.getByRole('alert');
  await refused.filter({hasText:'thông tin đăng nhập chưa đúng'}).waitFor();
  assert(await refused.evaluate(e => e === document.activeElement));
  assert.equal(await password.inputValue(),'');
  assert.deepEqual(await session(),[]);
  assert.equal(await area.count(),0);

  await password.focus();
  await page.keyboard.type(PASSWORD);
  answer = reply('POST','/v1/sessions');
  await page.keyboard.press('Enter');
  const signedIn = await answer;
  assert.equal(signedIn.status(),200);
  assert(signedIn.headers()['cache-control'].includes('no-store'));
  await area.waitFor();
  await area.getByText('Đang đăng nhập với '+EMAIL,{exact:true}).waitFor();
  const [cookie] = await session();
  assert(cookie && cookie.httpOnly && cookie.secure && cookie.sameSite === 'Strict' && cookie.path === '/v1');
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
  assert(!(await page.content()).includes(cookie.value));

  // The private area shows what the API stored: one consent granted and an empty library. The choices wait behind one line.
  const rights = page.locator('[data-account-rights]');
  assert.equal(await rights.evaluate(e => e.open),false);
  await rights.locator('summary').press('Enter');
  await consent('profile_storage').waitFor();
  assert.equal(await consent('profile_storage').isChecked(),true);
  assert.equal(await consent('ai_processing').isChecked(),false);
  assert.equal(await consent('marketing').isChecked(),false);
  await page.getByText('Bạn chưa lưu lá số nào.').waitFor();
  assert.equal(await page.locator('[data-account-history]').count(),0);
  assert.equal(await page.locator('.account-library a[href="/"]').innerText(),'Lập lá số mới');
  await snap('account-library');

  // A consent changed by keyboard reaches the database. The stage script reads it back afterwards.
  await consent('marketing').focus();
  answer = reply('PUT','/v1/me/consents');
  await page.keyboard.press('Space');
  assert.equal((await answer).status(),200);
  await page.locator('[data-account-consent="marketing"]:checked:enabled').waitFor();
  // The box was locked while it was saved. The keyboard is still on it.
  await page.locator('[data-account-consent="marketing"]:focus').waitFor();

  // The session survives a reload and holds the stored choice. Signing out revokes it on the server.
  await page.reload();
  await area.getByText('Đang đăng nhập với '+EMAIL,{exact:true}).waitFor();
  await rights.locator('summary').press('Enter');
  await page.locator('[data-account-consent="marketing"]:checked').waitFor();
  await page.getByText('Bạn chưa lưu lá số nào.').waitFor();
  answer = reply('DELETE','/v1/sessions');
  await button('Đăng xuất').press('Enter');
  assert.equal((await answer).status(),200);
  await title('Đăng nhập');
  assert.equal(await area.count(),0);
  assert.deepEqual(await session(),[]);
  assert.equal(await page.evaluate(() => fetch('/v1/me',{cache:'no-store'}).then(r => r.status)),401);
  await page.context().addCookies([{...cookie,expires:-1}]);
  assert.equal(await page.evaluate(() => fetch('/v1/me',{cache:'no-store'}).then(r => r.status)),401);
  await page.context().clearCookies({name:'tuvi_session'});
  assert.deepEqual(writes,['POST /v1/sessions','POST /v1/sessions','PUT /v1/me/consents','DELETE /v1/sessions']);
};
