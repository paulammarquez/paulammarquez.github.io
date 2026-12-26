import json, struct

# ---------------------------------------------------------------- gen helpers
FUNCS = r"""
bq(x, b0, b1, b2, a1, a2) {
	History x1(0), x2(0), y1(0), y2(0);
	y = b0*x + b1*x1 + b2*x2 - a1*y1 - a2*y2;
	y = fixdenorm(fixnan(y));
	y = clamp(y, -64, 64);
	x2 = x1;
	x1 = x;
	y2 = y1;
	y1 = y;
	return y;
}

peakco(f, gdb, q) {
	A = pow(10, gdb/40);
	w = twopi*f/samplerate;
	al = sin(w)/(2*q);
	cw = cos(w);
	n = 1 + al/A;
	return (1 + al*A)/n, (-2*cw)/n, (1 - al*A)/n, (-2*cw)/n, (1 - al/A)/n;
}

lshco(f, gdb) {
	A = pow(10, gdb/40);
	w = twopi*f/samplerate;
	cw = cos(w);
	al = sin(w)*0.5*sqrt(2);
	sa = 2*sqrt(A)*al;
	n = (A + 1) + (A - 1)*cw + sa;
	return A*((A + 1) - (A - 1)*cw + sa)/n, 2*A*((A - 1) - (A + 1)*cw)/n, A*((A + 1) - (A - 1)*cw - sa)/n, -2*((A - 1) + (A + 1)*cw)/n, ((A + 1) + (A - 1)*cw - sa)/n;
}

hshco(f, gdb) {
	A = pow(10, gdb/40);
	w = twopi*f/samplerate;
	cw = cos(w);
	al = sin(w)*0.5*sqrt(2);
	sa = 2*sqrt(A)*al;
	n = (A + 1) - (A - 1)*cw + sa;
	return A*((A + 1) + (A - 1)*cw + sa)/n, -2*A*((A - 1) + (A + 1)*cw)/n, A*((A + 1) + (A - 1)*cw - sa)/n, 2*((A - 1) - (A + 1)*cw)/n, ((A + 1) - (A - 1)*cw - sa)/n;
}

hpco(f, q) {
	w = twopi*f/samplerate;
	cw = cos(w);
	al = sin(w)/(2*q);
	n = 1 + al;
	return ((1 + cw)*0.5)/n, (-(1 + cw))/n, ((1 + cw)*0.5)/n, (-2*cw)/n, (1 - al)/n;
}

lpco(f, q) {
	w = twopi*f/samplerate;
	cw = cos(w);
	al = sin(w)/(2*q);
	n = 1 + al;
	return ((1 - cw)*0.5)/n, (1 - cw)/n, ((1 - cw)*0.5)/n, (-2*cw)/n, (1 - al)/n;
}

bpco(f, q) {
	w = twopi*f/samplerate;
	cw = cos(w);
	al = sin(w)/(2*q);
	n = 1 + al;
	return al/n, 0, (-al)/n, (-2*cw)/n, (1 - al)/n;
}

smoothavg(x, c) {
	History a(0);
	a = a + c*(x - a);
	return a;
}
"""


class Filters:
    """Coefficients stored in History, recomputed every 32 samples."""
    def __init__(self):
        self.decl, self.upd = [], []

    def add(self, name, call):
        self.decl.append(f"History {name}0(1), {name}1(0), {name}2(0), {name}3(0), {name}4(0);")
        self.upd.append(f"\t\tt0, t1, t2, t3, t4 = {call};\n\t\t{name}0 = t0; {name}1 = t1; {name}2 = t2; {name}3 = t3; {name}4 = t4;")

    def c(self, name):
        return f"{name}0, {name}1, {name}2, {name}3, {name}4"

    def block(self):
        return ("t0 = 0; t1 = 0; t2 = 0; t3 = 0; t4 = 0;\n"
                "tick = (tick + 1) % 32;\n"
                "if (tick == 0) {\n" + "\n".join(self.upd) + "\n}\n")


# ---------------------------------------------------------------- TRACK DSP
def track_code():
    F = Filters()
    F.add("HP", "hpco(hpf, 0.707)")
    F.add("MU", "peakco(350, mud, 1.0)")
    F.add("PR", "peakco(3500, pres, 0.9)")
    F.add("AI", "hshco(12000, air)")
    F.add("BP", "bpco(7000, 1.5)")
    F.add("DS", "hshco(5000, -dgr)")
    F.add("ML", "hpco(120, 0.707)")
    F.add("DH", "hshco(6000, -depth*8)")
    F.add("LP", "lpco(4000, 0.707)")
    F.add("LA", "lpco(150, 0.707)")
    F.add("VL", "lpco(20000*pow(0.25, vint), 0.707)")
    F.add("AB", "bpco(350, 1.0)")
    F.add("AP", "bpco(3500, 0.9)")
    F.add("AH", "hpco(9000, 0.707)")
    c = F.c
    code = FUNCS + r"""
dcb(x) {
	History px(0), py(0);
	y = x - px + 0.9995*py;
	y = fixdenorm(fixnan(y));
	px = x;
	py = y;
	return y;
}

Param gain(0, min=-24, max=24);
Param polarity(0, min=0, max=1);
Param hpf(20, min=20, max=500);
Param mud(0, min=-12, max=6);
Param pres(0, min=-12, max=12);
Param air(0, min=-12, max=12);
Param comp(0, min=0, max=1);
Param deess(0, min=0, max=1);
Param sat(0, min=0, max=1);
Param width(1, min=0, max=2);
Param pan(0, min=-1, max=1);
Param depth(0, min=0, max=1);
Param monolow(0, min=0, max=1);
Param learn(0, min=0, max=1);
Param vint(0, min=0, max=1);
Param estab(0, min=0, max=1);

History tick(-1);
""" + "\n".join(F.decl) + r"""
History cenv(0), senv(0), dgr(0), ph(0), msq(0), mlr(0), mll(0), mrr(0);
History lsum(0), lcnt(0), lmeas(-70), dcav(0), lsE(0), lmE(0);
History sLM(0), sPR(0), sAI(0), sSB(0), sLo(0), sLS(0), lpk(0);
History rmsS(0), rmsL(0.0001), rg(0), rinit(0), rcnt(0);
Delay erL(8192);
Delay erR(8192);

sr = samplerate;
""" + F.block() + r"""
inL = clamp(fixnan(in1), -16, 16);
inR = clamp(fixnan(in2), -16, 16);

// ---- ganancia automatica + analisis para la auto-mezcla (mientras learn = 1)
amid = (inL + inR)*0.5;
aside = (inL - inR)*0.5;
ab1 = bq(amid, """ + c("AB") + r""");
ab2 = bq(amid, """ + c("AP") + r""");
ab3 = bq(amid, """ + c("AH") + r""");
ab4 = bq(amid, """ + c("BP") + r""");
alm = bq(amid, """ + c("LA") + r""");
als = bq(aside, """ + c("LA") + r""");
en = (inL*inL + inR*inR)*0.5;
if (change(learn > 0.5) > 0) {
	lsum = 0;
	lcnt = 0;
	sLM = 0; sPR = 0; sAI = 0; sSB = 0; sLo = 0; sLS = 0; lpk = 0;
}
if (learn > 0.5) {
	if (en > 0.000001) {
		lsum = lsum + en;
		lcnt = lcnt + 1;
		sLM = sLM + ab1*ab1;
		sPR = sPR + ab2*ab2;
		sAI = sAI + ab3*ab3;
		sSB = sSB + ab4*ab4;
		sLo = sLo + alm*alm;
		sLS = sLS + als*als;
		lpk = max(lpk, max(abs(inL), abs(inR)));
	}
	if (lcnt > 0) {
		lmeas = 10*log10(lsum/lcnt);
	}
}
s3 = max(sLM + sPR + sAI, 0.000000000001);

// ---- DC offset (medicion) + bloqueo
dcc = 1 - exp(-1/(5*sr));
dcav = dcav + dcc*((inL + inR)*0.5 - dcav);
dcdb = atodb(max(abs(dcav), 0.0000001));

pol = 1 - 2*(polarity > 0.5);
g = dbtoa(gain)*pol;
xl = dcb(inL*g);
xr = dcb(inR*g);

// ---- EQ
xl = bq(xl, """ + c("HP") + r""");
xr = bq(xr, """ + c("HP") + r""");
xl = bq(xl, """ + c("MU") + r""");
xr = bq(xr, """ + c("MU") + r""");
xl = bq(xl, """ + c("PR") + r""");
xr = bq(xr, """ + c("PR") + r""");
xl = bq(xl, """ + c("AI") + r""");
xr = bq(xr, """ + c("AI") + r""");

// ---- estabilizador de volumen: solo baja lo que se dispara por encima del nivel habitual
lev = (xl*xl + xr*xr)*0.5;
if (lev > rmsS) {
	rmsS = rmsS + (1 - exp(-1/(0.04*sr)))*(lev - rmsS);
} else {
	rmsS = rmsS + (1 - exp(-1/(0.06*sr)))*(lev - rmsS);
}
dS = 10*log10(max(rmsS, 0.0000000001));
if (dS > -50) {
	rcnt = rcnt + 1;
	if (rinit < 0.5 && rcnt > 0.3*sr) {
		rmsL = rmsS;
		rinit = 1;
	}
}
dL = 10*log10(max(rmsL, 0.0000000001));
if (dS > -50 && rinit > 0.5) {
	if (abs(dS - dL) < 6) {
		rmsL = rmsL + (1 - exp(-1/(3*sr)))*(lev - rmsL);
	} else {
		rmsL = rmsL + (1 - exp(-1/(12*sr)))*(lev - rmsL);
	}
}
rthr = 6 - 4*estab;
want = -clamp(dS - dL - rthr, 0, 24)*rinit*(estab > 0.001);
if (want < rg) {
	rg = rg + (1 - exp(-1/(0.01*sr)))*(want - rg);
} else {
	rg = rg + (1 - exp(-1/(0.12*sr)))*(want - rg);
}
rgain = dbtoa(rg);
xl = xl*rgain;
xr = xr*rgain;

// ---- compresor (un solo control)
lvl = max(abs(xl), abs(xr));
attc = 1 - exp(-1/(0.010*sr));
relc = 1 - exp(-1/(0.120*sr));
if (lvl > cenv) {
	cenv = cenv + attc*(lvl - cenv);
} else {
	cenv = cenv + relc*(lvl - cenv);
}
cthr = -8 - comp*22;
crat = 1 + comp*4;
over = atodb(max(cenv, 0.000001)) - cthr;
grdb = 0;
kt = 0;
if (over > 3) {
	grdb = over*(1 - 1/crat);
} else if (over > -3) {
	kt = over + 3;
	grdb = (1 - 1/crat)*kt*kt/12;
}
mk = comp*(-cthr)*(1 - 1/crat)*0.4;
cg = dbtoa(mk - grdb);
xl = xl*cg;
xr = xr*cg;

// ---- de-esser (shelf dinamico desde 5 kHz)
sb = bq((xl + xr)*0.5, """ + c("BP") + r""");
sat1 = 1 - exp(-1/(0.001*sr));
srl = 1 - exp(-1/(0.060*sr));
av = abs(sb);
if (av > senv) {
	senv = senv + sat1*(av - senv);
} else {
	senv = senv + srl*(av - senv);
}
dthr = -20 - deess*20;
dgr = clamp((atodb(max(senv, 0.000001)) - dthr)*0.7, 0, 12)*(deess > 0.001);
xl = bq(xl, """ + c("DS") + r""");
xr = bq(xr, """ + c("DS") + r""");

// ---- saturacion
sk = 1 + sat*4;
xl = mix(xl, tanh(xl*sk)/sk, sat);
xr = mix(xr, tanh(xr*sk)/sk, sat);

// ---- vintage: recorte de agudos tipo cinta
vam = min(1, vint*4);
xl = mix(xl, bq(xl, """ + c("VL") + r"""), vam);
xr = mix(xr, bq(xr, """ + c("VL") + r"""), vam);

// ---- ancho estereo + graves en mono
mid = (xl + xr)*0.5;
side = (xl - xr)*0.5*width;
sideh = bq(side, """ + c("ML") + r""");
side = mix(side, sideh, monolow > 0.5);
xl = mid + side;
xr = mid - side;

// ---- profundidad: menos brillo, menos nivel, primeras reflexiones
erL.write(xl);
erR.write(xr);
rl = erL.read(mstosamps(11))*0.6 + erR.read(mstosamps(19))*0.4 + erL.read(mstosamps(29))*0.3;
rr = erR.read(mstosamps(13))*0.6 + erL.read(mstosamps(17))*0.4 + erR.read(mstosamps(31))*0.3;
rl = bq(rl, """ + c("LP") + r""");
rr = bq(rr, """ + c("LP") + r""");
dl = bq(xl, """ + c("DH") + r""");
dr = bq(xr, """ + c("DH") + r""");
dlev = dbtoa(-depth*4);
xl = dl*dlev + rl*depth*0.35;
xr = dr*dlev + rr*depth*0.35;

// ---- paneo (sin subir el lado fuerte)
ang = (pan + 1)*pi*0.25;
gl = min(1, cos(ang)*sqrt(2));
gr2 = min(1, sin(ang)*sqrt(2));
ol = xl*gl;
outr = xr*gr2;

// ---- medidores
pk = max(abs(ol), abs(outr));
phr = exp(-1/(1.5*sr));
if (pk > ph) {
	ph = pk;
} else {
	ph = ph*phr;
}
mc = 1 - exp(-1/(0.3*sr));
msq = msq + mc*((ol*ol + outr*outr)*0.5 - msq);
mll = mll + mc*(ol*ol - mll);
mrr = mrr + mc*(outr*outr - mrr);
mlr = mlr + mc*(ol*outr - mlr);
corr = 1;
if (mll*mrr > 0.000000000001) {
	corr = mlr/sqrt(mll*mrr);
}
omid = (ol + outr)*0.5;
oside = (ol - outr)*0.5;
lmv = bq(omid, """ + c("LA") + r""");
lsv = bq(oside, """ + c("LA") + r""");
lac = 1 - exp(-1/sr);
lmE = lmE + lac*(lmv*lmv - lmE);
lsE = lsE + lac*(lsv*lsv - lsE);
lsratio = -60;
if (lmE + lsE > 0.000000001) {
	lsratio = 10*log10(max(lsE, 0.000000000001)/max(lmE, 0.000000000001));
}

out1 = fixnan(ol);
out2 = fixnan(outr);
out3 = max(atodb(max(ph, 0.0000001)), -70);
out4 = max(10*log10(max(msq, 0.00000001)), -70);
out5 = corr;
out6 = lmeas;
out7 = grdb;
out8 = dgr;
out9 = lsratio;
out10 = dcdb;
out11 = 10*log10(max(sLM, 0.000000000001)/s3);
out12 = 10*log10(max(sPR, 0.000000000001)/s3);
out13 = 10*log10(max(sAI, 0.000000000001)/s3);
out14 = 10*log10(max(sSB, 0.000000000001)/s3);
out15 = atodb(max(lpk, 0.0000001)) - lmeas;
out16 = 10*log10(max(sLS, 0.000000000001)/max(sLo, 0.000000000001));
out17 = rg;
"""
    return code


# ---------------------------------------------------------------- MASTER DSP
BANDS = [50, 120, 350, 1000, 3000, 10000]


def master_code():
    F = Filters()
    F.add("HP", "hpco(hpf, 0.707)")
    F.add("LO", "lshco(90, eqlo)")
    F.add("LM", "peakco(300, eqlomid, 0.8)")
    F.add("PR", "peakco(3000, eqpres, 0.8)")
    F.add("AI", "hshco(10000, eqair)")
    F.add("MB", "hpco(monof, 0.707)")
    F.add("VL", "lpco(20000*pow(0.25, vint), 0.707)")
    F.add("K1", "hshco(1681.97, 4.0)")
    F.add("K2", "hpco(38.13, 0.5)")
    for i, f in enumerate(BANDS):
        F.add(f"B{i}", f"bpco({f}, 1.0)")
    c = F.c

    bands = ""
    for i in range(len(BANDS)):
        bands += (f"bm{i} = bq(mm, {c(f'B{i}')});\n"
                  f"br{i} = bq(rm, {c(f'B{i}')});\n"
                  f"em{i} = smoothavg(bm{i}*bm{i}, bc);\n"
                  f"er{i} = smoothavg(br{i}*br{i}, bc);\n"
                  f"d{i} = act*(10*log10(max(em{i}, 0.000000000001)/tm) - 10*log10(max(er{i}, 0.000000000001)/tr));\n")

    code = FUNCS + r"""
kw(x, s0, s1, s2, s3, s4, h0, h1, h2, h3, h4) {
	y = bq(x, s0, s1, s2, s3, s4);
	return bq(y, h0, h1, h2, h3, h4);
}

tpk(x) {
	History z1(0), z2(0), z3(0);
	y0 = z3;
	y1 = z2;
	y2 = z1;
	y3 = x;
	c0 = y1;
	c1 = 0.5*(y2 - y0);
	c2 = y0 - 2.5*y1 + 2*y2 - 0.5*y3;
	c3 = 0.5*(y3 - y0) + 1.5*(y1 - y2);
	m = abs(y1);
	m = max(m, abs(((c3*0.25 + c2)*0.25 + c1)*0.25 + c0));
	m = max(m, abs(((c3*0.5 + c2)*0.5 + c1)*0.5 + c0));
	m = max(m, abs(((c3*0.75 + c2)*0.75 + c1)*0.75 + c0));
	z3 = z2;
	z2 = z1;
	z1 = x;
	return m;
}

Param rstm(0, min=0, max=1);
Param ingain(0, min=-24, max=24);
Param hpf(10, min=10, max=60);
Param eqlo(0, min=-12, max=12);
Param eqlomid(0, min=-12, max=12);
Param eqpres(0, min=-12, max=12);
Param eqair(0, min=-12, max=12);
Param cthr(-18, min=-40, max=0);
Param cratio(2, min=1, max=10);
Param catt(30, min=0.1, max=100);
Param crel(200, min=10, max=1000);
Param cmix(1, min=0, max=1);
Param cmake(0, min=0, max=12);
Param satdrive(1, min=1, max=8);
Param satmix(0, min=0, max=1);
Param width(1, min=0, max=2);
Param monob(1, min=0, max=1);
Param monof(120, min=40, max=300);
Param limdrive(0, min=0, max=24);
Param lceil(-1, min=-6, max=0);
Param refon(0, min=0, max=1);
Param ab(0, min=0, max=1);
Param vint(0, min=0, max=1);
Buffer refbuf("pau_ref_empty");

History tick(-1);
""" + "\n".join(F.decl) + r"""
History cenv(0), lenv(1), lsm(1), ridx(0), absm(0);
History sst(0), smo(0), srs(0), bctr(0), isum(0), icnt(0), integ(-70), tpmax(0);
History mll(0), mrr(0), mlr(0);
Delay dlL(4096);
Delay dlR(4096);
Delay dst(600000);
Delay dmo(200000);
Delay drs(600000);

sr = samplerate;
""" + F.block() + r"""
ig = dbtoa(ingain);
xl = clamp(fixnan(in1), -16, 16)*ig;
xr = clamp(fixnan(in2), -16, 16)*ig;

// ---- limpieza de subgraves + EQ
xl = bq(xl, """ + c("HP") + r""");
xr = bq(xr, """ + c("HP") + r""");
xl = bq(xl, """ + c("LO") + r""");
xr = bq(xr, """ + c("LO") + r""");
xl = bq(xl, """ + c("LM") + r""");
xr = bq(xr, """ + c("LM") + r""");
xl = bq(xl, """ + c("PR") + r""");
xr = bq(xr, """ + c("PR") + r""");
xl = bq(xl, """ + c("AI") + r""");
xr = bq(xr, """ + c("AI") + r""");

// ---- compresor glue (stereo linkeado, knee 6 dB, paralelo)
attc = 1 - exp(-1/(catt*0.001*sr));
relc = 1 - exp(-1/(crel*0.001*sr));
lvl = max(abs(xl), abs(xr));
if (lvl > cenv) {
	cenv = cenv + attc*(lvl - cenv);
} else {
	cenv = cenv + relc*(lvl - cenv);
}
over = atodb(max(cenv, 0.000001)) - cthr;
grdb = 0;
kt = 0;
if (over > 3) {
	grdb = over*(1 - 1/cratio);
} else if (over > -3) {
	kt = over + 3;
	grdb = (1 - 1/cratio)*kt*kt/12;
}
cg = dbtoa(cmake - grdb);
xl = mix(xl, xl*cg, cmix);
xr = mix(xr, xr*cg, cmix);

// ---- saturacion de cinta
sk = satdrive;
xl = mix(xl, tanh(xl*sk)/sk, satmix);
xr = mix(xr, tanh(xr*sk)/sk, satmix);

// ---- vintage: agudos de cinta + hiss sutil
vam = min(1, vint*4);
hs = dbtoa(-66)*vint;
xl = mix(xl, bq(xl + noise()*hs, """ + c("VL") + r"""), vam);
xr = mix(xr, bq(xr + noise()*hs, """ + c("VL") + r"""), vam);

// ---- imagen estereo + graves en mono
mid = (xl + xr)*0.5;
side = (xl - xr)*0.5*width;
sideh = bq(side, """ + c("MB") + r""");
side = mix(side, sideh, monob > 0.5);
xl = mid + side;
xr = mid - side;

// ---- limitador con lookahead de 3 ms
la = floor(0.003*sr);
ca = dbtoa(lceil - 0.6);   // margen interno para que el true peak quede bajo el techo
dg = dbtoa(limdrive);
yl = xl*dg;
yr = xr*dg;
pk = max(max(abs(yl), abs(yr)), max(tpk(yl), tpk(yr)));   // detecta también los picos entre muestras
gt = min(1, ca/max(pk, 0.000000001));
lrc = 1 - exp(-1/(0.08*sr));
if (gt < lenv) {
	lenv = gt;
} else {
	lenv = lenv + lrc*(gt - lenv);
}
lac = 1 - exp(-1/(la*0.2));
if (lenv < lsm) {
	lsm = lsm + lac*(lenv - lsm);
} else {
	lsm = lenv;
}
dlL.write(yl);
dlR.write(yr);
ol = clamp(dlL.read(la)*lsm, -ca, ca);
outr = clamp(dlR.read(la)*lsm, -ca, ca);

// ---- referencia (loop interno)
rlen = dim(refbuf);
rch = channels(refbuf);
refL = 0;
refR = 0;
act = 0;
if (refon > 0.5 && rlen > 1) {
	act = 1;
	ridx = ridx + 1;
	if (ridx >= rlen) {
		ridx = 0;
	}
	refL = peek(refbuf, ridx, 0);
	refR = refL;
	if (rch > 1) {
		refR = peek(refbuf, ridx, 1);
	}
}

// ---- loudness (BS.1770 aprox, K-weighting)
kl = kw(ol, """ + c("K1") + ", " + c("K2") + r""");
kr = kw(outr, """ + c("K1") + ", " + c("K2") + r""");
rkl = kw(refL, """ + c("K1") + ", " + c("K2") + r""");
rkr = kw(refR, """ + c("K1") + ", " + c("K2") + r""");
en = kl*kl + kr*kr;
ren = rkl*rkl + rkr*rkr;
nst = floor(3*sr);
nmo = floor(0.4*sr);
sst = max(sst + en - dst.read(nst), 0);
dst.write(en);
smo = max(smo + en - dmo.read(nmo), 0);
dmo.write(en);
srs = max(srs + ren - drs.read(nst), 0);
drs.write(ren);
stL = max(-0.691 + 10*log10(max(sst/nst, 0.0000000001)), -70);
moL = max(-0.691 + 10*log10(max(smo/nmo, 0.0000000001)), -70);
refST = max(-0.691 + 10*log10(max(srs/nst, 0.0000000001)), -70);

if (change(rstm) != 0) {
	isum = 0;
	icnt = 0;
	integ = -70;
	tpmax = 0;
}
bctr = bctr + 1;
if (bctr >= floor(0.1*sr)) {
	bctr = 0;
	if (moL > -70 && moL > integ - 10) {
		isum = isum + smo/nmo;
		icnt = icnt + 1;
		integ = -0.691 + 10*log10(isum/icnt);
	}
}

// ---- true peak (interpolacion 4x)
tpmax = max(tpmax, max(tpk(ol), tpk(outr)));
tpdb = max(atodb(max(tpmax, 0.0000001)), -70);

// ---- correlacion de fase
cc = 1 - exp(-1/(0.3*sr));
mll = mll + cc*(ol*ol - mll);
mrr = mrr + cc*(outr*outr - mrr);
mlr = mlr + cc*(ol*outr - mlr);
corr = 1;
if (mll*mrr > 0.000000000001) {
	corr = mlr/sqrt(mll*mrr);
}

// ---- comparacion espectral con la referencia (6 bandas, relativo al total)
bc = 1 - exp(-1/(2*sr));
mm = (ol + outr)*0.5;
rm = (refL + refR)*0.5;
tm = max(smoothavg(mm*mm, bc), 0.000000000001);
tr = max(smoothavg(rm*rm, bc), 0.000000000001);
""" + bands + r"""
// ---- A/B con la referencia igualada en loudness
mdb = 0;
if (act > 0.5 && refST > -60 && stL > -60) {
	mdb = clamp(stL - refST, -24, 24);
}
absm = absm + 0.002*((ab > 0.5)*act - absm);
mg = dbtoa(mdb);

out1 = fixnan(mix(ol, refL*mg, absm));
out2 = fixnan(mix(outr, refR*mg, absm));
out3 = stL;
out4 = integ;
out5 = tpdb;
out6 = corr;
out7 = grdb*cmix;
out8 = atodb(max(lsm, 0.0000001));
out9 = d0;
out10 = d1;
out11 = d2;
out12 = d3;
out13 = d4;
out14 = d5;
out15 = refST;
out16 = (integ > -60) ? (tpdb - integ) : 20;
"""
    return code


# ---------------------------------------------------------------- patcher builder
APPV = {"major": 8, "minor": 6, "revision": 2, "architecture": "x64", "modernui": 1}
LBL = [0.6, 0.6, 0.6, 1.0]
HDR = [0.85, 0.55, 0.85, 1.0]


class P:
    def __init__(self):
        self.boxes, self.lines, self.n = [], [], 0

    def add(self, b, pres=None):
        self.n += 1
        i = f"obj-{self.n}"
        b["id"] = i
        if "patching_rect" not in b:
            k = self.n
            b["patching_rect"] = [20 + (k // 50) * 230, 20 + (k % 50) * 34, 150, 22]
        if pres:
            b["presentation"] = 1
            b["presentation_rect"] = pres
        self.boxes.append({"box": b})
        return i

    def obj(self, text, ni, no, ot=None):
        return self.add({"maxclass": "newobj", "text": text, "numinlets": ni, "numoutlets": no,
                         "outlettype": ot if ot is not None else [""] * no})

    def msg(self, text):
        return self.add({"maxclass": "message", "text": text, "numinlets": 2, "numoutlets": 1, "outlettype": [""]})

    def comment(self, text, pres, size=9.0, color=None, bold=False):
        b = {"maxclass": "comment", "text": text, "numinlets": 1, "numoutlets": 0, "fontsize": size,
             "textcolor": color or LBL}
        if bold:
            b["fontface"] = 1
        return self.add(b, pres)

    def c(self, a, ao, b, bi):
        self.lines.append({"patchline": {"source": [a, ao], "destination": [b, bi]}})

    def dial(self, var, long, short, mn, mx, init, unit, pres, exp=1.0):
        return self.add({"maxclass": "live.dial", "numinlets": 1, "numoutlets": 2, "outlettype": ["", "float"],
                         "parameter_enable": 1, "varname": var, "fontsize": 9.0,
                         "saved_attribute_attributes": {"valueof": {
                             "parameter_longname": long, "parameter_shortname": short, "parameter_type": 0,
                             "parameter_mmin": mn, "parameter_mmax": mx, "parameter_initial_enable": 1,
                             "parameter_initial": [init], "parameter_unitstyle": unit,
                             "parameter_exponent": exp}}}, pres)

    def text(self, var, long, short, off, on, pres, mode=1):
        return self.add({"maxclass": "live.text", "mode": mode, "text": off, "texton": on, "fontsize": 9.0,
                         "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 1,
                         "varname": var,
                         "saved_attribute_attributes": {"valueof": {
                             "parameter_longname": long, "parameter_shortname": short, "parameter_type": 2,
                             "parameter_enum": ["off", "on"], "parameter_mmax": 1,
                             "parameter_initial_enable": 1, "parameter_initial": [0]}}}, pres)

    def menu(self, var, long, short, items, pres):
        return self.add({"maxclass": "live.menu", "numinlets": 1, "numoutlets": 3,
                         "outlettype": ["", "", "float"], "parameter_enable": 1, "varname": var, "fontsize": 9.0,
                         "saved_attribute_attributes": {"valueof": {
                             "parameter_longname": long, "parameter_shortname": short, "parameter_type": 2,
                             "parameter_enum": items, "parameter_mmax": len(items) - 1,
                             "parameter_initial_enable": 1, "parameter_initial": [0]}}}, pres)

    def num(self, pres):
        return self.add({"maxclass": "flonum", "numinlets": 1, "numoutlets": 2, "outlettype": ["", "bang"],
                         "parameter_enable": 0, "numdecimalplaces": 1, "ignoreclick": 1, "fontsize": 10.0,
                         "triangle": 0, "bgcolor": [0.12, 0.12, 0.12, 1.0], "textcolor": [0.9, 0.9, 0.9, 1.0]},
                        pres)

    def meter(self, pres):
        return self.add({"maxclass": "live.meter~", "numinlets": 1, "numoutlets": 1, "outlettype": ["list"]}, pres)

    def gen(self, code, nouts):
        boxes = [{"box": {"id": "obj-1", "maxclass": "codebox", "code": code, "fontface": 0,
                          "fontname": "<Monospaced>", "fontsize": 12.0, "numinlets": 2, "numoutlets": nouts,
                          "outlettype": [""] * nouts, "patching_rect": [30, 60, 900, 700]}},
                 {"box": {"id": "obj-2", "maxclass": "newobj", "text": "in 1", "numinlets": 0, "numoutlets": 1,
                          "outlettype": [""], "patching_rect": [30, 20, 30, 22]}},
                 {"box": {"id": "obj-3", "maxclass": "newobj", "text": "in 2", "numinlets": 0, "numoutlets": 1,
                          "outlettype": [""], "patching_rect": [400, 20, 30, 22]}}]
        lines = [{"patchline": {"source": ["obj-2", 0], "destination": ["obj-1", 0]}},
                 {"patchline": {"source": ["obj-3", 0], "destination": ["obj-1", 1]}}]
        for k in range(nouts):
            oid = f"obj-{4 + k}"
            boxes.append({"box": {"id": oid, "maxclass": "newobj", "text": f"out {k + 1}", "numinlets": 1,
                                  "numoutlets": 0, "patching_rect": [30 + k * 55, 790, 40, 22]}})
            lines.append({"patchline": {"source": ["obj-1", k], "destination": [oid, 0]}})
        sub = {"fileversion": 1, "appversion": APPV, "classnamespace": "dsp.gen", "rect": [100, 100, 1000, 850],
               "bglocked": 0, "openinpresentation": 0, "default_fontsize": 12.0, "default_fontface": 0,
               "default_fontname": "Arial", "gridonopen": 1, "gridsize": [15, 15], "gridsnaponopen": 1,
               "objectsnaponopen": 1, "statusbarvisible": 2, "toolbarvisible": 1, "boxes": boxes, "lines": lines}
        return self.add({"maxclass": "newobj", "text": "gen~", "numinlets": 2, "numoutlets": nouts,
                         "outlettype": ["signal"] * nouts, "patcher": sub,
                         "patching_rect": [20, 900, 400, 22]})

    def warn(self, src, cmp_text, on_text, off_text, pres):
        cmp = self.obj(cmp_text, 2, 1, ["int"])
        ch = self.obj("change", 1, 3, ["", "int", "int"])
        sel = self.obj("sel 1 0", 3, 3, ["bang", "bang", ""])
        m1, m0 = self.msg("set " + on_text), self.msg("set " + off_text)
        cm = self.comment(off_text, pres, 9.0, [0.75, 0.75, 0.75, 1.0])
        self.c(src, 0, cmp, 0); self.c(cmp, 0, ch, 0); self.c(ch, 0, sel, 0)
        self.c(sel, 0, m1, 0); self.c(sel, 1, m0, 0); self.c(m1, 0, cm, 0); self.c(m0, 0, cm, 0)
        return cmp

    def patcher(self, width):
        return {"patcher": {
            "fileversion": 1, "appversion": APPV, "classnamespace": "box", "rect": [40, 80, 1500, 950],
            "bglocked": 0, "openinpresentation": 1, "default_fontsize": 10.0, "default_fontface": 0,
            "default_fontname": "Arial", "gridonopen": 1, "gridsize": [8.0, 8.0], "gridsnaponopen": 1,
            "objectsnaponopen": 1, "statusbarvisible": 2, "toolbarvisible": 1, "lefttoolbarpinned": 0,
            "toptoolbarpinned": 0, "righttoolbarpinned": 0, "bottomtoolbarpinned": 0,
            "toolbars_unpinned_last_save": 0, "tallnewobj": 0, "boxanimatetime": 200, "enablehscroll": 1,
            "enablevscroll": 1, "devicewidth": float(width), "description": "", "digest": "", "tags": "",
            "style": "", "subpatcher_template": "", "assistshowspatchername": 0,
            "boxes": self.boxes, "lines": self.lines, "dependency_cache": [], "latency": 0, "is_mpe": 0,
            "external_mpe_tuning_enabled": 0, "minimum_live_version": "", "minimum_max_version": "",
            "platform_compatibility": 0, "autosave": 0}}


def write_amxd(path, patch, extras=None):
    """Formato de Live 11/12: chunk ptch con contenedor mx@c + directorio dlst."""
    import os, time
    name = os.path.basename(path)
    pt = patch["patcher"]
    params = {}
    for bx in pt["boxes"]:
        b = bx["box"]
        v = b.get("saved_attribute_attributes", {}).get("valueof")
        if v and b.get("parameter_enable"):
            params[b["id"]] = [v["parameter_longname"], v.get("parameter_shortname", ""), 0]
    params["parameterbanks"] = {}
    params["inherited_shortname"] = 1
    pt["parameters"] = params
    extras = extras or []
    pt["dependency_cache"] = [{"name": n, "type": t.strip(), "implicit": 1} for n, t, _ in extras]
    js = json.dumps(patch, ensure_ascii=False, indent=1).encode("utf-8") + b"\n\x00"
    be = lambda n: struct.pack(">I", n)
    def fld(tag, val):
        return tag + be(8 + len(val)) + val
    mdat = int(time.time()) + 2082844800
    def entry(typ, fname, size, off, flag):
        f = fname.encode("utf-8") + b"\x00"
        f += b"\x00" * ((4 - len(f) % 4) % 4)
        fields = (fld(b"type", typ) + fld(b"fnam", f) + fld(b"sz32", be(size)) + fld(b"of32", be(off)) +
                  fld(b"vers", be(0)) + fld(b"flag", be(flag)) + fld(b"mdat", be(mdat & 0xFFFFFFFF)))
        return b"dire" + be(8 + len(fields)) + fields
    blob, dires, off = js, entry(b"JSON", name, len(js), 16, 0x11), 16 + len(js)
    for n, t, data in extras:
        dires += entry(t.encode().ljust(4), n, len(data), off, 0)
        blob += data
        off += len(data)
    dlst = b"dlst" + be(8 + len(dires)) + dires
    ptch = b"mx@c" + be(16) + be(0) + be(16 + len(blob)) + blob + dlst
    data = b"ampf" + struct.pack("<I", 4) + b"aaaa" + b"ptch" + struct.pack("<I", len(ptch)) + ptch
    with open(path, "wb") as fh:
        fh.write(data)


def io(p, g, nouts_audio=2):
    pin = p.obj("plugin~", 2, 2, ["signal", "signal"])
    pout = p.obj("plugout~", 2, 0)
    p.c(pin, 0, g, 0); p.c(pin, 1, g, 1); p.c(g, 0, pout, 0); p.c(g, 1, pout, 1)
    dev = p.obj("live.thisdevice", 1, 3, ["bang", "int", "int"])
    return dev


def snap(p, g, outlet, ms=100):
    s = p.obj(f"snapshot~ {ms}", 2, 1, ["float"])
    p.c(g, outlet, s, 0)
    return s


# ================================================================ TRACK DEVICE
TRACK_PRESETS = [
    # name, hpf, mud, pres, air, comp, deess, sat, width, depth, monolow
    ("Neutro", 20, 0, 0, 0, 0, 0, 0, 1, 0, 0),
    ("Voz principal", 90, -2, 2, 2.5, 0.45, 0.4, 0.15, 1, 0, 1),
    ("Coros / voces dobles", 150, -3, 1, 3, 0.5, 0.5, 0.1, 1.4, 0.35, 1),
    ("Guitarra", 100, -2.5, 1.5, 1, 0.25, 0, 0.1, 1.2, 0.15, 1),
    ("Bajo", 30, -1.5, 1, -2, 0.5, 0, 0.25, 0, 0, 1),
    ("Bateria / bombo", 30, -3, 1.5, 1.5, 0.35, 0, 0.15, 1, 0, 1),
    ("Synth / pad", 120, -2, 0, 1, 0.2, 0, 0.05, 1.5, 0.4, 1),
    ("Piano / teclas", 60, -1.5, 0.5, 1, 0.25, 0, 0, 1.1, 0.1, 1),
    ("FX / ambiente", 200, -2, -1, 1, 0.1, 0, 0, 1.6, 0.6, 1),
]
TP_KEYS = ["hpf", "mud", "pres", "air", "comp", "deess", "sat", "width", "depth", "monolow"]


def build_track():
    p = P()
    g = p.gen(track_code(), 10)
    dev = io(p, g)
    preset_targets = {}

    def gd(param, long, short, mn, mx, init, unit, pres, exp=1.0):
        d = p.dial(param, long, short, mn, mx, init, unit, pres, exp)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(d, 0, pp, 0); p.c(pp, 0, g, 0); p.c(dev, 0, d, 0)
        preset_targets[param] = d
        return d

    def gt(param, long, short, off, on, pres):
        t = p.text(param, long, short, off, on, pres)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(t, 0, pp, 0); p.c(pp, 0, g, 0); p.c(dev, 0, t, 0)
        preset_targets[param] = t
        return t

    # headers
    p.comment("PAU MIX · PISTA", [4, 0, 140, 14], 9.5, HDR, True)
    p.comment("EQ", [150, 0, 90, 14], 9.0, HDR, True)
    p.comment("DINÁMICA", [245, 0, 90, 14], 9.0, HDR, True)
    p.comment("ESPACIO", [340, 0, 90, 14], 9.0, HDR, True)
    p.comment("ANÁLISIS", [440, 0, 170, 14], 9.0, HDR, True)

    # preset menu + apply
    names = [t[0] for t in TRACK_PRESETS]
    mn = p.menu("instrumento", "Instrumento", "Instr", names, [4, 16, 136, 16])
    apply = p.text("aplicar", "Aplicar preset", "Aplicar", "Aplicar", "Aplicar", [4, 35, 64, 16], mode=0)
    holder = p.obj("i", 2, 1, ["int"])
    tb = p.obj("t b", 1, 1, ["bang"])
    p.c(mn, 0, holder, 1); p.c(apply, 0, tb, 0); p.c(tb, 0, holder, 0)
    sel = p.obj("sel " + " ".join(str(i) for i in range(len(names))), 2, len(names) + 1,
                ["bang"] * len(names) + [""])
    p.c(holder, 0, sel, 0)
    send = p.obj("s ---pst", 1, 0)
    for i, pr in enumerate(TRACK_PRESETS):
        m = p.msg(", ".join(f"{k} {v}" for k, v in zip(TP_KEYS, pr[1:])))
        p.c(sel, i, m, 0); p.c(m, 0, send, 0)

    gt("polarity", "Polaridad", "Pol", "Ø normal", "Ø invertida", [72, 35, 68, 16])
    gt("monolow", "Mono graves", "MonoLo", "Graves estéreo", "Graves en mono", [4, 54, 136, 16])

    # auto gain
    p.comment("Ganancia auto", [4, 72, 136, 13], 8.5)
    target = p.dial("objetivo", "Objetivo RMS", "Objetivo", -30, -6, -18, 4, [0, 84, 44, 48])
    p.c(dev, 0, target, 0)
    gain = gd("gain", "Ganancia", "Gain", -24, 24, 0, 4, [46, 84, 44, 48])
    learn = p.text("learn", "Aprender nivel", "Learn", "Aprender", "Midiendo…", [92, 88, 50, 18])
    p.comment("Medido", [92, 108, 50, 12], 8.0)
    meas_num = p.num([92, 120, 50, 15])

    # dials
    gd("hpf", "Corte graves", "HPF", 20, 500, 20, 3, [150, 14, 44, 48], 2.0)
    gd("mud", "Barro 350Hz", "Barro", -12, 6, 0, 4, [195, 14, 44, 48])
    gd("pres", "Presencia 3.5k", "Presencia", -12, 12, 0, 4, [150, 80, 44, 48])
    gd("air", "Aire 12k", "Aire", -12, 12, 0, 4, [195, 80, 44, 48])
    gd("comp", "Compresion", "Comp", 0, 1, 0, 1, [245, 14, 44, 48])
    gd("deess", "De-esser", "De-ess", 0, 1, 0, 1, [290, 14, 44, 48])
    gd("sat", "Saturacion", "Sat", 0, 1, 0, 1, [245, 80, 44, 48])
    gd("width", "Ancho", "Ancho", 0, 2, 1, 1, [340, 14, 44, 48])
    gd("pan", "Paneo", "Pan", -1, 1, 0, 1, [385, 14, 44, 48])
    gd("depth", "Profundidad", "Prof", 0, 1, 0, 1, [340, 80, 44, 48])

    # learn logic: when learn goes 1 -> 0, gain = target - measured
    tii = p.obj("t i i", 1, 2, ["int", "int"])
    p.c(learn, 0, tii, 0)
    pl = p.obj("prepend learn", 2, 1)
    p.c(tii, 1, pl, 0); p.c(pl, 0, g, 0)
    s0 = p.obj("sel 0", 2, 2, ["bang", ""])
    p.c(tii, 0, s0, 0)
    fm = p.obj("f -70.", 2, 1, ["float"])
    p.c(s0, 0, fm, 0)
    sm = snap(p, g, 5)
    p.c(sm, 0, fm, 1); p.c(sm, 0, meas_num, 0)
    spl = p.obj("split -60. 0.", 3, 2, ["", ""])
    sub = p.obj("!- -18.", 2, 1, ["float"])
    clip = p.obj("clip -24. 24.", 3, 1, [""])
    p.c(fm, 0, spl, 0); p.c(spl, 0, sub, 0); p.c(target, 0, sub, 1); p.c(sub, 0, clip, 0); p.c(clip, 0, gain, 0)

    # preset routing
    rp = p.obj("r ---pst", 0, 1)
    keys = TP_KEYS
    rt = p.obj("route " + " ".join(keys), 2, len(keys) + 1)
    p.c(rp, 0, rt, 0)
    for i, k in enumerate(keys):
        p.c(rt, i, preset_targets[k], 0)

    # analysis displays
    rows = [("Pico (dBFS)", 2), ("RMS (dBFS)", 3), ("Correlación", 4), ("GR comp (dB)", 6), ("GR de-ess (dB)", 7)]
    snaps = {}
    for r, (lab, o) in enumerate(rows):
        y = 15 + r * 15
        p.comment(lab, [440, y, 100, 14], 8.5)
        n = p.num([545, y, 50, 14])
        s = snap(p, g, o)
        p.c(s, 0, n, 0)
        snaps[o] = s
    s_ls = snap(p, g, 8, 250)
    s_dc = snap(p, g, 9, 250)
    p.warn(snaps[2], "> -0.3", "(!) Picos al máximo: bajá Gain", "OK · picos", [440, 92, 175, 13])
    p.warn(snaps[4], "< -0.05", "(!) Fase: probá Polaridad o Ancho", "OK · fase", [440, 106, 175, 13])
    p.warn(s_ls, "> -12.", "(!) Graves en estéreo: activá Mono graves", "OK · graves", [440, 120, 175, 13])
    p.warn(s_dc, "> -60.", "(!) DC offset detectado (ya filtrado)", "OK · sin DC", [440, 134, 175, 13])

    m1, m2 = p.meter([620, 14, 8, 135]), p.meter([630, 14, 8, 135])
    p.c(g, 0, m1, 0); p.c(g, 1, m2, 0)
    return p.patcher(645)


# ================================================================ MASTER DEVICE
STYLES = [
    # name, examples, eqlo, eqlomid, eqpres, eqair, cthr, cratio, catt, crel, cmix, satdrive, satmix, width, monob, monof, lceil, target
    ("Neutro / transparente", "Punto de partida sin color", 0, 0, 0, 0, -18, 1.5, 30, 200, 1, 1, 0, 1, 1, 100, -1, -14),
    ("Dream pop / shoegaze", "Cocteau Twins / Beach House / Slowdive", 0.5, -1, -0.5, 1.5, -20, 1.8, 40, 300, 0.7, 1.5, 0.25, 1.2, 1, 120, -1, -12),
    ("Pop", "Dua Lipa / Paramore / Taylor Swift", 1, -1, 1, 1.5, -16, 2.5, 20, 150, 1, 1.5, 0.15, 1.1, 1, 120, -2, -10),
    ("Indie / rock alternativo", "Arctic Monkeys / The Strokes / Radiohead", 0.5, -1, 1, 0.5, -18, 2, 30, 200, 0.8, 2, 0.3, 1.05, 1, 120, -2, -11),
    ("Hip hop / trap", "Kendrick Lamar / Travis Scott / Duki", 2, -1.5, 0.5, 1, -14, 3, 30, 120, 1, 2, 0.3, 1, 1, 150, -2, -9),
    ("Electrónica / house", "Daft Punk / Disclosure / Fred again..", 1.5, -1, 0.5, 1.5, -12, 3, 10, 100, 1, 2, 0.25, 1.1, 1, 150, -2, -9),
    ("Techno", "Charlotte de Witte / Amelie Lens / Richie Hawtin", 1.5, -1.5, 0, 1, -12, 3, 10, 80, 1, 2.5, 0.3, 1.05, 1, 150, -2, -8),
    ("R&B / soul", "SZA / Frank Ocean / H.E.R.", 1.5, -1.5, 0, 1.5, -18, 2, 40, 200, 0.8, 1.5, 0.2, 1.1, 1, 120, -2, -11),
    ("Ambient / experimental", "Brian Eno / Grouper / Tim Hecker", 0, -0.5, -1, 1, -24, 1.3, 80, 500, 0.5, 1, 0, 1.3, 1, 100, -1, -16),
    ("Folk / acústico", "Bon Iver / Phoebe Bridgers / Jorge Drexler", 0, -1, 0.5, 1, -20, 1.5, 40, 250, 0.7, 1, 0.1, 1.05, 1, 100, -1, -14),
    ("Rock nacional", "Soda Stereo / Spinetta / Cerati", 0.5, -1, 1, 1, -18, 2, 30, 200, 0.8, 2, 0.25, 1.05, 1, 120, -2, -11),
    ("Metal", "Deftones / Gojira / Metallica", 1, -2, 1.5, 1, -12, 3, 15, 120, 1, 2.5, 0.3, 1, 1, 150, -2, -8),
    ("Reggaetón / urbano", "Bad Bunny / Bizarrap / Karol G", 2, -1.5, 1, 1, -14, 3, 20, 120, 1, 2, 0.25, 1.05, 1, 150, -2, -8),
    ("Jazz", "Bill Evans / Kamasi Washington / Snarky Puppy", 0, -0.5, 0, 0.5, -24, 1.3, 50, 300, 0.5, 1, 0, 1.05, 1, 80, -1, -16),
    ("Lo-fi", "Nujabes / J Dilla / Tomppabeats", 1, 0, -1.5, -3, -18, 2.5, 30, 200, 0.8, 3, 0.5, 0.9, 1, 120, -1, -12),
]
ST_KEYS = ["eqlo", "eqlomid", "eqpres", "eqair", "cthr", "cratio", "catt", "crel", "cmix", "satdrive", "satmix",
           "width", "monob", "monof", "lceil", "target"]


def build_master():
    p = P()
    g = p.gen(master_code(), 16)
    dev = io(p, g)
    tg = {}

    def gd(param, long, short, mn, mx, init, unit, pres, exp=1.0):
        d = p.dial(param, long, short, mn, mx, init, unit, pres, exp)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(d, 0, pp, 0); p.c(pp, 0, g, 0); p.c(dev, 0, d, 0)
        tg[param] = d
        return d

    def gt(param, long, short, off, on, pres, init_bang=True):
        t = p.text(param, long, short, off, on, pres)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(t, 0, pp, 0); p.c(pp, 0, g, 0)
        if init_bang:
            p.c(dev, 0, t, 0)
        tg[param] = t
        return t

    H = lambda t, x, w: p.comment(t, [x, 0, w, 14], 9.0, HDR, True)
    p.comment("PAU MIX · MASTER", [4, 0, 170, 14], 9.5, HDR, True)
    H("EQ", 180, 135); H("COMPRESOR", 318, 135); H("COLOR / ESTÉREO", 456, 135)
    H("LIMITADOR", 594, 95); H("MEDICIÓN", 694, 180); H("REFERENCIA", 905, 230)

    # --- style
    names = [s[0] for s in STYLES]
    mn = p.menu("estilo", "Estilo", "Estilo", names, [4, 16, 170, 16])
    apply = p.text("aplicar", "Aplicar estilo", "Aplicar", "Aplicar estilo", "Aplicar estilo", [4, 35, 82, 16], mode=0)
    holder = p.obj("i", 2, 1, ["int"])
    tb = p.obj("t b", 1, 1, ["bang"])
    p.c(mn, 0, holder, 1); p.c(apply, 0, tb, 0); p.c(tb, 0, holder, 0)
    n = len(names)
    sel = p.obj("sel " + " ".join(str(i) for i in range(n)), 2, n + 1, ["bang"] * n + [""])
    p.c(holder, 0, sel, 0)
    send = p.obj("s ---pst", 1, 0)
    for i, st in enumerate(STYLES):
        m = p.msg(", ".join(f"{k} {v}" for k, v in zip(ST_KEYS, st[2:])))
        p.c(sel, i, m, 0); p.c(m, 0, send, 0)
    # examples text follows the menu directly
    ex = p.comment("Ejemplos: " + STYLES[0][1], [4, 54, 170, 28], 8.5)
    sel2 = p.obj("sel " + " ".join(str(i) for i in range(n)), 2, n + 1, ["bang"] * n + [""])
    p.c(mn, 0, sel2, 0)
    for i, st in enumerate(STYLES):
        m = p.msg("set Ejemplos: " + st[1])
        p.c(sel2, i, m, 0); p.c(m, 0, ex, 0)

    # --- loudness target + auto
    target = p.dial("target", "Objetivo LUFS", "Objetivo", -20, -6, -14, 4, [4, 86, 44, 48])
    p.c(dev, 0, target, 0)
    tg["target"] = target
    adj = p.text("ajustar", "Llevar a objetivo", "Ajustar", "Llevar al objetivo", "Llevar al objetivo",
                 [52, 92, 122, 16], mode=0)
    rst = p.text("resetmed", "Reset medicion", "Reset", "Reset medición", "Reset medición", [52, 112, 122, 16],
                 mode=0)
    p.comment("Reproducí la parte más fuerte y tocá «Llevar al objetivo»", [4, 136, 172, 28], 8.0)

    # --- EQ
    gd("hpf", "Limpieza subgraves", "Sub HPF", 10, 60, 10, 3, [180, 14, 44, 48], 1.5)
    gd("eqlo", "Graves 90Hz", "Graves", -12, 12, 0, 4, [225, 14, 44, 48])
    gd("eqlomid", "Medios-graves 300Hz", "Med-grav", -12, 12, 0, 4, [270, 14, 44, 48])
    gd("eqpres", "Presencia 3k", "Presencia", -12, 12, 0, 4, [180, 80, 44, 48])
    gd("eqair", "Aire 10k", "Aire", -12, 12, 0, 4, [225, 80, 44, 48])
    gd("ingain", "Entrada", "Entrada", -24, 24, 0, 4, [270, 80, 44, 48])

    # --- comp
    gd("cthr", "Comp umbral", "Umbral", -40, 0, -18, 4, [318, 14, 44, 48])
    gd("cratio", "Comp ratio", "Ratio", 1, 10, 2, 1, [363, 14, 44, 48], 2.0)
    gd("catt", "Comp ataque", "Ataque", 0.1, 100, 30, 2, [408, 14, 44, 48], 2.0)
    gd("crel", "Comp release", "Release", 10, 1000, 200, 2, [318, 80, 44, 48], 2.0)
    gd("cmix", "Comp mezcla", "Mezcla", 0, 1, 1, 1, [363, 80, 44, 48])
    gd("cmake", "Comp makeup", "Makeup", 0, 12, 0, 4, [408, 80, 44, 48])
    p.comment("GR", [318, 134, 30, 14], 8.5)
    ngr = p.num([345, 134, 45, 14])
    p.c(snap(p, g, 6), 0, ngr, 0)

    # --- color / stereo
    gd("satdrive", "Saturacion drive", "Drive", 1, 8, 1, 1, [456, 14, 44, 48], 2.0)
    gd("satmix", "Saturacion mezcla", "Sat mix", 0, 1, 0, 1, [501, 14, 44, 48])
    gd("width", "Ancho estereo", "Ancho", 0, 2, 1, 1, [546, 14, 44, 48])
    gd("monof", "Mono hasta", "Mono Hz", 40, 300, 120, 3, [456, 80, 44, 48], 1.5)
    gt("monob", "Graves en mono", "Mono", "Graves estéreo", "Graves mono", [501, 92, 88, 16])

    # --- limiter
    lim = gd("limdrive", "Limitador drive", "Drive", 0, 24, 0, 4, [594, 14, 44, 48])
    ceilD = gd("lceil", "Techo true peak", "Techo", -6, 0, -1, 4, [639, 14, 44, 48])
    p.comment("GR lim", [594, 70, 45, 14], 8.5)
    nlg = p.num([639, 70, 45, 14])
    p.c(snap(p, g, 7), 0, nlg, 0)

    # --- metering
    rows = [("Short-term (LUFS)", 2), ("Integrado (LUFS)", 3), ("True peak máx (dBTP)", 4), ("PLR (dB)", 15),
            ("Correlación", 5)]
    S = {}
    for r, (lab, o) in enumerate(rows):
        y = 15 + r * 15
        p.comment(lab, [694, y, 118, 14], 8.5)
        nn = p.num([815, y, 52, 14])
        s = snap(p, g, o)
        p.c(s, 0, nn, 0)
        S[o] = s
    p.comment("Spotify ajusta (dB)", [694, 90, 118, 14], 8.5)
    nsp = p.num([815, 90, 52, 14])
    sp = p.obj("!- -14.", 2, 1, ["float"])
    p.c(S[3], 0, sp, 0); p.c(sp, 0, nsp, 0)

    tpc = p.warn(S[4], "> -1.", "(!) True peak sobre el techo", "OK · true peak", [694, 108, 200, 13])
    cplus = p.obj("+ 0.05", 2, 1, [""])
    p.c(ceilD, 0, cplus, 0); p.c(cplus, 0, tpc, 1)
    p.warn(S[5], "< -0.05", "(!) Fase: revisá el ancho estéreo", "OK · fase", [694, 122, 200, 13])
    plr = p.warn(S[15], "< 6.", "(!) Poco rango dinámico (PLR < 6)", "OK · dinámica", [694, 136, 200, 13])

    # gate PLR warning until something has been measured: integ > -60
    # (PLR is meaningless before integrated exists; acceptable — values start large)

    # reset + adjust logic
    tbr = p.obj("t b", 1, 1, ["bang"])
    cnt = p.obj("counter 0 1", 3, 4, ["int", "", "", "int"])
    pr = p.obj("prepend rstm", 2, 1)
    p.c(rst, 0, tbr, 0); p.c(tbr, 0, cnt, 0); p.c(cnt, 0, pr, 0); p.c(pr, 0, g, 0)

    tba = p.obj("t b", 1, 1, ["bang"])
    fi = p.obj("f -70.", 2, 1, ["float"])
    p.c(S[3], 0, fi, 1)
    spl = p.obj("split -60. 0.", 3, 2, ["", ""])
    dif = p.obj("!- -14.", 2, 1, ["float"])
    pl = p.obj("+ 0.", 2, 1, ["float"])
    cl = p.obj("clip 0. 24.", 3, 1, [""])
    p.c(adj, 0, tba, 0); p.c(tba, 0, fi, 0); p.c(fi, 0, spl, 0); p.c(spl, 0, dif, 0)
    p.c(target, 0, dif, 1); p.c(dif, 0, pl, 0); p.c(lim, 0, pl, 1); p.c(pl, 0, cl, 0); p.c(cl, 0, lim, 0)

    # meters
    m1, m2 = p.meter([877, 14, 8, 135]), p.meter([887, 14, 8, 135])
    p.c(g, 0, m1, 0); p.c(g, 1, m2, 0)

    # --- reference
    drop = p.add({"maxclass": "live.drop", "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""],
                  "parameter_enable": 1, "varname": "refdrop", "fontsize": 9.0,
                  "saved_attribute_attributes": {"valueof": {"parameter_longname": "Archivo referencia",
                                                             "parameter_shortname": "Ref", "parameter_type": 4,
                                                             "parameter_invisible": 1}}},
                 [905, 14, 230, 34])
    buf = p.obj("buffer~ ---ref", 2, 2, ["float", "bang"])
    prep = p.obj("prepend replace", 2, 1)
    p.c(drop, 0, prep, 0); p.c(prep, 0, buf, 0); p.c(dev, 0, drop, 0)
    lm = p.obj("loadmess refbuf ---ref", 1, 1)
    tbb = p.obj("t b", 1, 1, ["bang"])
    p.c(buf, 0, tbb, 0); p.c(buf, 1, tbb, 0); p.c(tbb, 0, lm, 0); p.c(lm, 0, g, 0)
    gt("refon", "Analizar referencia", "Analizar", "Analizar: off", "Analizando", [905, 52, 112, 16])
    gt("ab", "Escuchar referencia", "A/B", "Escuchando: mezcla", "Escuchando: REF", [1022, 52, 113, 16],
       init_bang=False)
    bands = ["Sub 50", "Graves 120", "Med-grav 350", "Medios 1k", "Presencia 3k", "Aire 10k"]
    for i, b in enumerate(bands):
        col, row = i % 2, i // 2
        x, y = 905 + col * 116, 72 + row * 16
        p.comment(b, [x, y, 70, 14], 8.5)
        nb = p.num([x + 70, y, 42, 14])
        p.c(snap(p, g, 8 + i, 250), 0, nb, 0)
    p.comment("Diferencia en dB: + = tu mezcla tiene más que la referencia en esa banda. "
              "La ref se iguala en volumen al escuchar (A/B).", [905, 122, 232, 40], 8.0)

    # preset routing
    rp = p.obj("r ---pst", 0, 1)
    rt = p.obj("route " + " ".join(ST_KEYS), 2, len(ST_KEYS) + 1)
    p.c(rp, 0, rt, 0)
    for i, k in enumerate(ST_KEYS):
        p.c(rt, i, tg[k], 0)
    return p.patcher(1140)


if __name__ == "__main__":
    write_amxd("Pau Mix Track.amxd", build_track())
    write_amxd("Pau Mix Master.amxd", build_master())
    with open("track_gen.txt", "w") as f:
        f.write(track_code())
    with open("master_gen.txt", "w") as f:
        f.write(master_code())
    print("ok")
