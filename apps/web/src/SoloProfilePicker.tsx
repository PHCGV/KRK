import { useCallback, useEffect, useReducer, useRef, useState, type FormEvent } from 'react';
import { SoloHistory } from './SoloHistory';
import { createProfile, initialProfilePicker, listProfiles, profileOptions, reduceProfiles, type LocalProfile } from './solo-profiles';

export function SoloProfilePicker({ title, selectedId = '', admissionError, choose, back, trackTitle }: {
  title: string; selectedId?: string; admissionError?: string; choose: (profile?: LocalProfile) => void; back: () => void;
  trackTitle: (id: string) => string | undefined;
}) {
  const [state, dispatch] = useReducer(reduceProfiles, selectedId, initialProfilePicker);
  const [historyOpen, setHistoryOpen] = useState(false);
  const requests = useRef<{ mounted: boolean; creating: boolean; list?: AbortController }>({
    mounted: false, creating: false,
  });
  const reload = useCallback(() => {
    requests.current.list?.abort();
    const list = new AbortController();
    requests.current.list = list;
    dispatch({ type: 'loading' });
    void listProfiles(list.signal).then(profiles => {
      if (!list.signal.aborted) dispatch({ type: 'listed', profiles });
    }).catch(error => {
      if (!list.signal.aborted) dispatch({ type: 'list-error',
        message: error instanceof Error ? error.message : 'Não foi possível carregar os perfis.' });
    });
  }, []);

  useEffect(() => {
    requests.current.mounted = true;
    reload();
    return () => {
      requests.current.mounted = false;
      requests.current.list?.abort();
    };
  }, [reload]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (requests.current.creating) return;
    requests.current.creating = true;
    dispatch({ type: 'creating' });
    try {
      const profile = await createProfile(state.name);
      if (requests.current.mounted) {
        dispatch({ type: 'created', profile });
        reload();
      }
    } catch (error) {
      if (requests.current.mounted) dispatch({ type: 'create-error',
        message: error instanceof Error ? error.message : 'Não foi possível criar o perfil.' });
    } finally {
      requests.current.creating = false;
    }
  }

  const selected = state.profiles.find(profile => profile.id === state.selectedId);
  const unavailable = state.selectedId !== '' && !selected;
  return <section aria-labelledby="solo-profile-title">
    <div className="page-heading">
      <div><h1 id="solo-profile-title">Escolher perfil</h1><p>{title}</p></div>
      <button onClick={back}>Voltar à gravação</button>
    </div>
    {admissionError && state.selectedId === selectedId && <p role="alert" className="notice error">{admissionError}</p>}
    <div className="preview">
      <label>Perfil do cantor
        <select value={state.selectedId} onChange={event => {
          setHistoryOpen(false);
          dispatch({ type: 'selected', id: event.target.value });
        }}>
          <option value="">Sem perfil</option>
          {unavailable && <option value={state.selectedId} disabled>
            {state.loading ? 'Carregando perfil selecionado…' : 'Perfil selecionado indisponível'}
          </option>}
          {profileOptions(state.profiles).map(option => <option value={option.id} key={option.id}>{option.label}</option>)}
        </select>
      </label>
      {state.loading && <p role="status">Carregando perfis…</p>}
      {state.listError && <>
        <p role="alert" className="notice error">{state.listError}</p>
        <button onClick={reload}>Recarregar perfis</button>
      </>}
      <button className="primary" disabled={unavailable} onClick={() => {
        if (!unavailable) choose(selected);
      }}>{state.selectedId ? 'Cantar com este perfil' : 'Cantar sem perfil'}</button>
      {selected && <button aria-expanded={historyOpen} onClick={() => setHistoryOpen(open => !open)}>
        {historyOpen ? 'Ocultar histórico' : 'Ver histórico deste perfil'}
      </button>}
      {selected && historyOpen && <SoloHistory key={selected.id} profile={selected} trackTitle={trackTitle} />}
      <form onSubmit={event => void create(event)}>
        <label>Novo perfil
          <input value={state.name} required maxLength={300} disabled={state.creating}
            onChange={event => dispatch({ type: 'typed', name: event.target.value })} />
        </label>
        <button disabled={state.creating}>{state.creating ? 'Criando perfil…' : 'Criar perfil'}</button>
        {state.createError && <p role="alert" className="notice error">{state.createError}</p>}
        {state.created && <p role="status">Perfil criado. Selecione-o para usar nesta sessão.</p>}
      </form>
    </div>
  </section>;
}
