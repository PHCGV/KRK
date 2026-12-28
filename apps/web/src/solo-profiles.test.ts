import { afterEach, expect, it, vi } from 'vitest';
import { soloRequest } from './api';
import { createProfile, listProfiles, profileOptions, initialProfilePicker, reduceProfiles } from './solo-profiles';

afterEach(() => vi.unstubAllGlobals());

const first = { id: '00000000-0000-4000-8000-000000000001', name: '  Joana 山田  ' };
const second = { id: '00000000-0000-4000-8000-000000000002', name: first.name };

it('lists and creates Unicode profiles without modifying the submitted name', async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json({ profiles: [first, second] }))
    .mockResolvedValueOnce(Response.json(first, { status: 201 }));
  vi.stubGlobal('fetch', fetch);
  expect(await listProfiles()).toEqual([first, second]);
  expect(await createProfile(first.name)).toEqual(first);
  expect(fetch.mock.calls[0][0]).toBe('/api/profiles');
  expect(fetch.mock.calls[1][0]).toBe('/api/profiles');
  expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({ name: first.name });
});

it('omits the profile for anonymous singing and sends only the chosen ID when present', async () => {
  const fetch = vi.fn().mockImplementation(async () => Response.json({}));
  vi.stubGlobal('fetch', fetch);
  await soloRequest('solo', 'PUT', { trackId: 'track' });
  await soloRequest('next', 'PUT', { trackId: 'track', profileId: second.id });
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ track_id: 'track' });
  expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({ track_id: 'track', profile_id: second.id });
});

it('keeps homonyms separate by ID and never replaces the selection on a list update', () => {
  const options = profileOptions([first, second]);
  expect(options.map(option => option.id)).toEqual([first.id, second.id]);
  expect(options[0].label).not.toBe(options[1].label);
  const picker = initialProfilePicker(second.id);
  const reordered = reduceProfiles(picker, { type: 'listed', profiles: [second, first] });
  expect(reordered.selectedId).toBe(second.id);
  const missing = reduceProfiles(reordered, { type: 'listed', profiles: [first] });
  expect(missing.selectedId).toBe(second.id);
});

it('keeps typed text and selection if creation fails and does not select a created homonym', () => {
  let picker = initialProfilePicker(second.id);
  picker = reduceProfiles(picker, { type: 'typed', name: first.name });
  picker = reduceProfiles(picker, { type: 'creating' });
  picker = reduceProfiles(picker, { type: 'create-error', message: 'Falha do serviço.' });
  expect(picker).toMatchObject({ name: first.name, selectedId: second.id, createError: 'Falha do serviço.' });
  const created = reduceProfiles(picker, { type: 'created', profile: first });
  expect(created).toMatchObject({ name: '', profiles: [first], selectedId: second.id });
});
