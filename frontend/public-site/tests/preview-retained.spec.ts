import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {reference,login,protectedInput,submit,inspect,record} from './preview-helpers';

test('F31-LIFE-WEB-001 retained ticket document reading invited account and administrator MFA',async({browser})=>{
  const checks=JSON.parse(readFileSync(resolve(reference.directory,'journey-checks.json'),'utf8'));
  const context=await browser.newContext(); const page=await context.newPage();
  try {
    await login(page,'doctor'); await page.goto(checks.ticket.ticket);
    await expect(page.getByRole('heading',{level:1})).toHaveText(checks.ticket.folio);
    await expect(page.getByText('Descripción original sintética persistente F3.1',{exact:true})).toBeVisible();
    await expect(page.getByText('Nota interna Preview restringida',{exact:true})).toHaveCount(0);
    await inspect(page,'retained-ticket');
    await context.clearCookies(); await login(page,'owner'); await page.goto(checks.document.version);
    await expect(page.getByRole('heading',{level:1})).toHaveText(checks.document.title);
    await expect(page.getByRole('heading',{name:'Lectura confirmada',exact:true})).toBeVisible();
    const pending=page.waitForEvent('download'); await page.getByRole('button',{name:/^Descargar /}).first().click();
    expect(await (await pending).failure()).toBeNull(); await inspect(page,'retained-document');
    await context.clearCookies(); await login(page,'admin'); await page.goto('/portal/admin/users/');
    await expect(page.getByRole('heading',{level:1})).toHaveText('Personas de la institución'); await inspect(page,'retained-admin-mfa');
    await context.clearCookies(); const account=JSON.parse(readFileSync(resolve(reference.directory,checks.account_file),'utf8'));
    await page.goto('/portal/login/'); await protectedInput(page,'email',account.email); await protectedInput(page,'password',account.password); await submit(page);
    await expect(page.getByRole('heading',{level:1})).toContainText('Bienvenido');
    await page.goto('/portal/documents/pending/'); await expect(page.locator('article')).not.toHaveCount(0);
    record('retained-browser-validation',{status:'PASS',instance_id:reference.instance_id,restored_from:reference.restored_from??null,ticket:checks.ticket.ticket,document:checks.document.version,acknowledgement_preserved:true,administrator_mfa:'PASS',invited_account_login:'PASS',download:'PASS'});
  } finally {await context.close();}
});
