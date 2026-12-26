import { test, expect } from 'e2e';

test.describe('missing essentials', () => {
  test('names the attachments it could not find in a najem okazjonalny', async ({ app, screen }) => {
    await app.open('/');
    await screen.getByLabel(/^Umowa w pliku PDF/).setInputFiles('../contracts/synthetic/okazjonalny-bez-zalacznikow.pdf');
    await screen.getByRole('radio', /^Najem okazjonalny/).check();
    await screen.getByRole('radio', /^Nie prowadzi działalności/).check();
    await screen.getByRole('button', 'Dalej: podgląd tekstu').tap();
    await screen.getByRole('button', 'Wyślij i sprawdź').tap();

    const finding = screen.getByRole('article').filter({ hasText: 'Załączniki do umowy' });
    await expect(finding).toContainText('Nie znaleźliśmy w tym pliku');
    await expect(finding).toContainText('wskazania innego lokalu');
    await expect(finding.getByRole('link', 'art. 19a ust. 2')).toBeVisible();
  });
});
