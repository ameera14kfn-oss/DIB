import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import express, {type NextFunction, type Request, type Response} from 'express';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BRIDGE_PATH = path.resolve(__dirname, 'DIB_Assurance_Hub', 'api_bridge.py');
const DB_FILE_PATH = path.resolve(__dirname, 'DIB_Assurance_Hub', 'data', 'cybr201.db');
const PORT = 3000;

const SESSION_SECRET = process.env.SESSION_SECRET || crypto.randomBytes(32).toString('hex');

interface TokenPayload {
  uid: number;
  purpose: 'auth' | 'pending_ack';
  exp: number;
}

function signToken(payload: TokenPayload): string {
  const body = Buffer.from(JSON.stringify(payload), 'utf8').toString('base64url');
  const sig = crypto.createHmac('sha256', SESSION_SECRET).update(body).digest('base64url');
  return `${body}.${sig}`;
}

function verifyToken(token: string | undefined): TokenPayload | null {
  if (!token) return null;
  const parts = token.split('.');
  if (parts.length !== 2) return null;
  const [body, sig] = parts;
  const expected = crypto.createHmac('sha256', SESSION_SECRET).update(body).digest('base64url');
  const sigBuf = Buffer.from(sig);
  const expBuf = Buffer.from(expected);
  if (sigBuf.length !== expBuf.length || !crypto.timingSafeEqual(sigBuf, expBuf)) {
    return null;
  }
  try {
    const parsed = JSON.parse(Buffer.from(body, 'base64url').toString('utf8')) as TokenPayload;
    if (!parsed.uid || !parsed.purpose || Date.now() > parsed.exp) return null;
    return parsed;
  } catch {
    return null;
  }
}

function extractBearer(req: Request): string | undefined {
  const header = req.headers.authorization || '';
  if (header.startsWith('Bearer ')) return header.slice(7).trim();
  return undefined;
}

function callBridge(action: string, actorId: number | null, payload: Record<string, unknown> = {}): Promise<any> {
  return new Promise((resolve, reject) => {
    const child = spawn('python3', [BRIDGE_PATH], {
      cwd: __dirname,
      stdio: ['pipe', 'pipe', 'pipe'],
      shell: false,
    });

    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on('data', (chunk) => {
      stderr += chunk.toString();
    });
    child.on('error', (err) => reject(err));
    child.on('close', (code) => {
      try {
        const parsed = JSON.parse(stdout.trim() || '{}');
        if (parsed.ok) {
          resolve(parsed.data);
        } else {
          const err: any = new Error(parsed.error || stderr || `Bridge failed (${code})`);
          err.statusCode = parsed.code || 400;
          reject(err);
        }
      } catch {
        reject(new Error(stderr || stdout || `Invalid bridge response (${code})`));
      }
    });

    child.stdin.write(JSON.stringify({action, actor_id: actorId, payload}));
    child.stdin.end();
  });
}

interface AuthedRequest extends Request {
  authPayload?: TokenPayload;
}

function requireAuth(req: AuthedRequest, res: Response, next: NextFunction) {
  const token = verifyToken(extractBearer(req));
  if (!token || token.purpose !== 'auth') {
    res.status(401).json({error: 'Authentication required.'});
    return;
  }
  req.authPayload = token;
  next();
}

function requireAnySession(req: AuthedRequest, res: Response, next: NextFunction) {
  const token = verifyToken(extractBearer(req));
  if (!token) {
    res.status(401).json({error: 'Session token required.'});
    return;
  }
  req.authPayload = token;
  next();
}

async function startServer() {
  // Run safe idempotent database migration on startup
  await callBridge('migrate', null, {});

  const app = express();
  app.use(express.json({limit: '8mb'}));

  // Public auth & bootstrap endpoints
  app.get('/api/bootstrap-status', async (_req, res) => {
    try {
      res.json(await callBridge('bootstrap_status', null));
    } catch (e: any) {
      res.status(e.statusCode || 500).json({error: e.message});
    }
  });

  app.post('/api/auth/auto-session', async (_req, res) => {
    try {
      const data = await callBridge('auto_session', null, {});
      const token = signToken({
        uid: data.user.id,
        purpose: 'auth',
        exp: Date.now() + 8 * 60 * 60 * 1000,
      });
      res.json({token, user: data.user});
    } catch (e: any) {
      res.status(e.statusCode || 500).json({error: e.message});
    }
  });

  app.post('/api/auth/bootstrap-admin', async (req, res) => {
    try {
      const data = await callBridge('bootstrap_admin', null, req.body);
      const token = signToken({
        uid: data.user.id,
        purpose: 'auth',
        exp: Date.now() + 8 * 60 * 60 * 1000,
      });
      res.json({token, user: data.user});
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/auth/login', async (req, res) => {
    try {
      const data = await callBridge('login', null, req.body);
      if (data.status === 'authenticated' && data.user) {
        const token = signToken({
          uid: data.user.id,
          purpose: 'auth',
          exp: Date.now() + 8 * 60 * 60 * 1000,
        });
        res.json({...data, token});
        return;
      }
      if (data.status === 'pending_policies' && data.user) {
        const pendingToken = signToken({
          uid: data.user.id,
          purpose: 'pending_ack',
          exp: Date.now() + 60 * 60 * 1000,
        });
        res.json({...data, pending_token: pendingToken});
        return;
      }
      res.status(401).json({error: data.message || 'Authentication failed.', status: data.status});
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/auth/register', async (req, res) => {
    try {
      const data = await callBridge('register', null, req.body);
      const pendingToken = signToken({
        uid: data.user.id,
        purpose: 'pending_ack',
        exp: Date.now() + 60 * 60 * 1000,
      });
      res.json({...data, pending_token: pendingToken});
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/auth/pending-policies', requireAnySession, async (req: AuthedRequest, res) => {
    try {
      const data = await callBridge('get_pending_policies', req.authPayload!.uid, {
        user_id: req.authPayload!.uid,
      });
      res.json(data);
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/auth/acknowledge', requireAnySession, async (req: AuthedRequest, res) => {
    try {
      const data = await callBridge('acknowledge_policy', req.authPayload!.uid, {
        user_id: req.authPayload!.uid,
        policy_id: req.body.policy_id,
        context: req.body.context || 'Registration',
      });
      let authToken: string | undefined;
      if (data.user && data.user.is_active === 1 && data.remaining_mandatory_count === 0) {
        authToken = signToken({
          uid: data.user.id,
          purpose: 'auth',
          exp: Date.now() + 8 * 60 * 60 * 1000,
        });
      }
      res.json({...data, token: authToken});
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/auth/logout', requireAnySession, async (req: AuthedRequest, res) => {
    try {
      await callBridge('logout', req.authPayload!.uid);
      res.json({ok: true});
    } catch {
      res.json({ok: true});
    }
  });

  // Authenticated routes
  app.get('/api/me', requireAuth, async (req: AuthedRequest, res) => {
    try {
      const data = await callBridge('me', req.authPayload!.uid);
      if (data.pending_policies && data.pending_policies.length > 0) {
        const pendingToken = signToken({
          uid: req.authPayload!.uid,
          purpose: 'pending_ack',
          exp: Date.now() + 60 * 60 * 1000,
        });
        res.json({...data, requires_ack: true, pending_token: pendingToken});
        return;
      }
      res.json(data);
    } catch (e: any) {
      res.status(e.statusCode || 401).json({error: e.message});
    }
  });

  app.get('/api/dashboard', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('dashboard', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/profile', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('profile', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/org-assets', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('org_assets_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/organizations', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('add_organization', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/organizations/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_organization', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/departments', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('add_department', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/departments/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_department', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/assets', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('add_asset', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/assets/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_asset', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/policies', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('policies_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/policies', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('create_policy', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/policies/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('edit_policy', req.authPayload!.uid, {...req.body, policy_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/policies/:id/submit', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('submit_policy', req.authPayload!.uid, {...req.body, policy_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/policies/:id/publish', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('publish_policy', req.authPayload!.uid, {policy_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/policies/:id/archive', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('archive_policy', req.authPayload!.uid, {...req.body, policy_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/controls', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('controls_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/controls', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('create_control', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/controls/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('edit_control', req.authPayload!.uid, {...req.body, control_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/controls/:id/submit', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('submit_control', req.authPayload!.uid, {...req.body, control_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/controls/:id/publish', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('publish_control', req.authPayload!.uid, {control_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/controls/:id/archive', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('archive_control', req.authPayload!.uid, {...req.body, control_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/control-assets', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('link_asset_control', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/approvals', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('approvals_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/approvals/:id/review', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('review_approval', req.authPayload!.uid, {...req.body, request_id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/change-requests', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('create_change_request', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/change-requests/:id/review', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(
        await callBridge('review_change_request', req.authPayload!.uid, {
          ...req.body,
          change_request_id: Number(req.params.id),
        }),
      );
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/evidence-assessments', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('evidence_assessments_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/evidence', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('upload_evidence', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/evidence/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_evidence_metadata', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/assessments/run-automated', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('run_automated_assessments', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/assessments/manual', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('record_manual_assessment', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/assessments/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_assessment', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/risks', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('risks_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/risks', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('create_risk', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/risks/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_risk', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/findings', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('findings_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/findings', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('create_finding', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/findings/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_finding', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/incidents', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('incidents_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/incidents', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('create_incident', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/incidents/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_incident', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/incidents/:id/timeline', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(
        await callBridge('update_incident_timeline', req.authPayload!.uid, {
          ...req.body,
          incident_id: Number(req.params.id),
        }),
      );
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/remediation', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('remediation_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/corrective-actions', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('add_corrective_action', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/corrective-actions/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(
        await callBridge('update_corrective_action', req.authPayload!.uid, {
          ...req.body,
          action_id: Number(req.params.id),
          id: Number(req.params.id),
        }),
      );
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/retests', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('record_retest', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/retests/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('update_retest', req.authPayload!.uid, {...req.body, id: Number(req.params.id)}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/findings/:id/close', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(
        await callBridge('authorize_finding_closure', req.authPayload!.uid, {
          ...req.body,
          finding_id: Number(req.params.id),
        }),
      );
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/review-alerts', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('review_alerts', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/search', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('global_search', req.authPayload!.uid, {query: String(req.query.q || '')}));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/reports', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('reports_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/reports/pdf', requireAuth, async (req: AuthedRequest, res) => {
    try {
      const out = await callBridge('reports_pdf', req.authPayload!.uid);
      const buf = Buffer.from(out.pdf_base64, 'base64');
      res.setHeader('Content-Type', 'application/pdf');
      res.setHeader('Content-Disposition', 'attachment; filename="DIB_Assurance_Executive_Report.pdf"');
      res.send(buf);
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/audit-logs', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(
        await callBridge('audit_logs', req.authPayload!.uid, {
          limit: Number(req.query.limit || 300),
          action_filter: req.query.action_filter || 'All',
          entity_filter: req.query.entity_filter || 'All',
          search_query: String(req.query.q || ''),
        }),
      );
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/admin', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('admin_data', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/admin/users', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('admin_create_user', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/admin/users/:id', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(
        await callBridge('admin_update_user', req.authPayload!.uid, {
          ...req.body,
          target_user_id: Number(req.params.id),
        }),
      );
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.put('/api/admin/settings', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('admin_update_settings', req.authPayload!.uid, req.body));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.post('/api/admin/backup', requireAuth, async (req: AuthedRequest, res) => {
    try {
      res.json(await callBridge('admin_backup', req.authPayload!.uid));
    } catch (e: any) {
      res.status(e.statusCode || 400).json({error: e.message});
    }
  });

  app.get('/api/admin/download-db', requireAuth, async (req: AuthedRequest, res) => {
    try {
      await callBridge('admin_data', req.authPayload!.uid);
      if (!fs.existsSync(DB_FILE_PATH)) {
        res.status(404).json({error: 'Database file not found.'});
        return;
      }
      res.download(DB_FILE_PATH, 'cybr201.db');
    } catch (e: any) {
      res.status(e.statusCode || 403).json({error: e.message});
    }
  });

  // Mount Vite middleware in development, static dist/ in production
  if (process.env.NODE_ENV !== 'production') {
    const {createServer: createViteServer} = await import('vite');
    const vite = await createViteServer({
      server: {middlewareMode: true},
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(__dirname, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`DIB Assurance Hub running at http://0.0.0.0:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start DIB Assurance Hub server:', err);
  process.exit(1);
});
