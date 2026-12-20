import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ArrowUpRight, BriefcaseBusiness, MapPin } from 'lucide-react';
import { format, formatDistanceToNow, parseISO } from 'date-fns';
import { useRecommendations } from '@/hooks/useRecommendations';
import { useSystemStatus } from '@/hooks/useSystemStatus';
import { Flight } from '@/components/Flight';
import './Today.css';

const age = (date: string) => formatDistanceToNow(parseISO(date), { addSuffix: true });

export function Today() {
  const [now, setNow] = useState(() => new Date());
  const night = now.getHours() < 6 || now.getHours() >= 18;
  useEffect(() => {
    let timer: number;
    function syncClock() {
      window.clearTimeout(timer);
      const current = new Date();
      setNow(current);
      timer = window.setTimeout(syncClock, 60000 - current.getTime() % 60000);
    }
    syncClock();
    document.addEventListener('visibilitychange', syncClock);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', syncClock);
    };
  }, []);

  const { data, isLoading, isError, isOwner } = useRecommendations(1, 20);
  const { data: status, isError: offline } = useSystemStatus();
  const items = data?.items ?? [];
  const lead = items.reduce((best, item) =>
    (item.match?.score ?? -1) > (best.match?.score ?? -1) ? item : best, items[0]);
  const job = lead?.job;
  const online = status?.engine_active && !offline;
  const run = status?.latest_execution_status;
  const rest = items.filter(item => item !== lead);

  return (
    <div className="briefing">
      <header className="flight-banner" data-sky={night ? 'night' : 'day'}>
        <Flight night={night} />
        <div className="flight-heading">
          <div className="log-label">{format(now, 'EEEE · d MMMM yyyy')}</div>
          <h1>Today<span>.</span></h1>
          <Link to="/system" className="flight-status">
            <i className={online ? 'connected' : ''}/>
            {offline ? 'Status unavailable' : !status ? 'Checking status…' : online ? 'Online' : 'Offline'}
            {run && <span>{run === "started" ? "Running" : `Last run ${run}`}{status?.last_sync && run !== 'started' && ' ' + age(status.last_sync)}</span>}
          </Link>
        </div>
      </header>
      <div className="brief-columns">
        <section className="brief-feature">
          <h2 className="log-label">Top match
            {lead && <time dateTime={lead.recommended_at}>{age(lead.recommended_at)}</time>}
          </h2>
          {job ? <article key={job.id}>
            {lead.match?.score != null && <div className="brief-score">
              <strong>{lead.match.score}</strong> / 100
              <span><i style={{ width: lead.match.score+'%' }} /></span>
            </div>}
            <h3><Link to={`/jobs/${job.id}`}>{job.title}</Link></h3>
            <strong className="brief-company">{job.company}</strong>
            <div className="brief-meta">
              {(job.location || job.remote) && <span><MapPin size={16}/>{[job.location, job.remote && 'Remote'].filter(Boolean).join(' · ')}</span>}
              {job.employment_type && <span><BriefcaseBusiness size={16}/>{job.employment_type}</span>}
            </div>
            {lead.match?.reasons?.length ? <ul>{lead.match.reasons.slice(0,3).map(reason =>
              <li key={reason.code}>{reason.message}</li>)}</ul> : null}
            <Link className="brief-action" to={`/jobs/${job.id}`}>View job <ArrowRight size={18}/></Link>
          </article> : <p role="status">{isLoading ? 'Loading jobs…' : isError ? 'Unable to load jobs. Please try again.' : isOwner ? 'No matches yet. Adjust your searches to find more roles.' : 'No matches yet.'}</p>}
          {isOwner && <Link className="brief-alt" to="/search">
            Manage searches <ArrowUpRight size={16}/>
          </Link>}
        </section>
        <section className="brief-feed">
          <h2 className="log-label">More matches
            <Link to="/jobs">All jobs {data && `(${data.total.toLocaleString()})`} <ArrowRight size={16}/></Link>
          </h2>
          <div className="brief-list" data-lenis-prevent>
            {rest.map(({job: role, match, recommended_at}, index) =>
              <Link className="brief-row" to={`/jobs/${role.id}`} key={role.id} style={{ animationDelay: Math.min(index,6)*55+'ms' }}>
                <span className="brief-index">{match?.score ?? '—'}</span>
                <div>
                  <h3>{role.title}</h3>
                  <div className="brief-byline"><b>{role.company}</b><time dateTime={recommended_at}>{age(recommended_at)}</time></div>
                  <small>{match?.reasons?.[0]?.message ?? role.location}</small>
                </div>
                <ArrowUpRight size={19}/>
              </Link>)}
            {!rest.length && <p>{isLoading ? 'Loading…' : isError ? 'Feed unavailable.' : 'No other jobs yet.'}</p>}
          </div>
        </section>
      </div>
    </div>
  );
}
