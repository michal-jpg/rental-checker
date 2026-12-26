import { test, expect } from 'e2e';

test.describe('ending the lease', () => {
  test('quotes a clause that lets the landlord end the lease without a reason', async ({ app, screen }) => {
    await app.open('/');
    await screen.getByLabel(/^Umowa w pliku PDF/).setInputFiles('../contracts/synthetic/zwykly-wypowiedzenie-bez-powodu.pdf');
    await screen.getByRole('radio', /^Najem zwykły/).check();
    await screen.getByRole('radio', /^Nie prowadzi działalności/).check();
    await screen.getByRole('button', 'Dalej: podgląd tekstu').tap();
    await screen.getByRole('button', 'Wyślij i sprawdź').tap();

    const finding = screen.getByRole('article').filter({ hasText: 'Wypowiedzenie bez powodu' });
    await expect(finding).toContainText('Prawdopodobna sprzeczność z prawem');
    await expect(finding).toContainText('Każda ze stron może wypowiedzieć umowę');
    await expect(finding.getByRole('link', 'art. 11 ust. 1')).toBeVisible();
  });
});
