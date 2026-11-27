function s = modelo_scara(q, dq, p)
% Modelo horizontal 2R. q [rad], dq [rad/s], m [kg], L/r [m], J [kg*m^2].
% L: distancias entre ejes y hasta la boquilla.
% r: distancias desde cada eje al centro de masa del conjunto que mueve.
% J: inercias de cada conjunto alrededor de su propio centro de masa.
% B: coeficientes viscosos articulares [N*m*s/rad].
arguments
    q (2,1) double {mustBeFinite}
    dq (2,1) double {mustBeFinite}
    p (1,1) struct
end
validateattributes(p.m, {'double'}, {'numel',2,'finite','positive'});
validateattributes(p.L, {'double'}, {'numel',2,'finite','positive'});
validateattributes(p.r, {'double'}, {'numel',2,'finite','nonnegative'});
validateattributes(p.J, {'double'}, {'numel',2,'finite','positive'});
validateattributes(p.B, {'double'}, {'numel',2,'finite','nonnegative'});

c = p.m(2)*p.L(1)*p.r(2);
d = p.J(2) + p.m(2)*p.r(2)^2;
a = p.J(1) + p.m(1)*p.r(1)^2 + p.m(2)*p.L(1)^2 + d;
s.M = [a+2*c*cos(q(2)), d+c*cos(q(2)); d+c*cos(q(2)), d];
h = c*sin(q(2));
s.coriolis = [-h*(2*dq(1)*dq(2)+dq(2)^2); h*dq(1)^2];
s.friccion = diag(p.B)*dq;
s.xy = p.L(1)*[cos(q(1)); sin(q(1))] + p.L(2)*[cos(sum(q)); sin(sum(q))];
% Linealizacion en reposo en q. Estados [q1 q2 dq1 dq2], entrada par.
s.A = [zeros(2), eye(2); zeros(2), -(s.M\diag(p.B))];
s.Bpar = [zeros(2); s.M\eye(2)];
end
