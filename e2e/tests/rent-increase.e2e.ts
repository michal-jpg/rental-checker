import { test, expect } from 'e2e';

test.describe('rent increase', () => {
  test('quotes a notice period that is too short and links to the law', async ({ app, screen }) => {
    await app.open('/');
    await screen.getByLabel(/^Umowa w pliku PDF/).setInputFiles('../contracts/synthetic/zwykly-podwyzka-po-miesiacu.pdf');
    await screen.getByRole('radio', /^Najem zwykły/).check();
    await screen.getByRole('radio', /^Nie prowadzi działalności/).check();
    await screen.getByRole('button', 'Dalej: podgląd tekstu').tap();
    await screen.getByRole('button', 'Wyślij i sprawdź').tap();

    const finding = screen.getByRole('article').filter({ hasText: 'Termin podwyżki czynszu' });
    await expect(finding).toContainText('Prawdopodobna sprzeczność z prawem');
    await expect(finding).toContainText('podwyższyć czynsz z zachowaniem miesięcznego okresu wypowiedzenia');
    await expect(finding.getByRole('link', 'art. 8a ust. 1–3')).toBeVisible();
  });
});
