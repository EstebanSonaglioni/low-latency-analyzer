import React from 'react';

const IncidentCard = ({ incident }) => {
  const isNoAffectation = incident.affectation === false;
  const isSequenceGap = incident.last_md_seq != null;

  return (
    <div className={`incident-card ${isNoAffectation ? 'no-affectation' : ''}`}>
      <div className={`incident-title ${isNoAffectation ? 'no-affectation' : ''}`}>
        {incident.id}
      </div>
      <div className="incident-field">
        <span className="incident-field-label">Type:</span>
        <span>{incident.type}</span>
      </div>
      <div className="incident-field">
        <span className="incident-field-label">Start Time:</span>
        <span>{incident.start_time}</span>
      </div>
      <div className="incident-field">
        <span className="incident-field-label">End Time:</span>
        <span>{incident.end_time}</span>
      </div>
      <div className="incident-field">
        <span className="incident-field-label">Duration:</span>
        <span>{incident.duration_seconds?.toFixed(2)} s</span>
      </div>
      {isSequenceGap ? (
        <>
          <div className="incident-field">
            <span className="incident-field-label">Last md_seq:</span>
            <span>{incident.last_md_seq}</span>
          </div>
          <div className="incident-field">
            <span className="incident-field-label">Next md_seq:</span>
            <span>{incident.next_md_seq}</span>
          </div>
          <div className="incident-field">
            <span className="incident-field-label">Missed:</span>
            <span>{incident.next_md_seq - incident.last_md_seq - 1}</span>
          </div>
        </>
      ) : (
        <div className="incident-field">
          <span className="incident-field-label">Highest Latency:</span>
          <span>{incident.highest_latency?.toFixed(1)} us</span>
        </div>
      )}
      <div className="incident-field">
        <span className="incident-field-label">Reason:</span>
        <span>{incident.reason}</span>
      </div>
      <div className="incident-field">
        <span className="incident-field-label">Evidence:</span>
        <span>{incident.evidence}</span>
      </div>
    </div>
  );
};

export default IncidentCard;
