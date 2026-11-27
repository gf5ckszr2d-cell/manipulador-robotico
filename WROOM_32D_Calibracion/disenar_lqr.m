function K = disenar_lqr()
% Modelo por eje en grados. Estados [posicion; velocidad], entrada aceleracion.
% Modelo cinematico nominal, sin identificacion del accionamiento STEP/DIR.
Ts = 0.020;
A = [1 Ts; 0 1];
B = [Ts^2/2; Ts];
Q = diag([25 4]);
R = 0.08;
K = dlqr(A, B, Q, R);
assert(all(abs(eig(A-B*K)) < 1), 'Modelo nominal inestable');
assert(norm(K-[16.118712 8.591128],inf) < 1e-5, 'Revisar ganancias del firmware');
fprintf('K = [%.8f %.8f]\n', K(1), K(2));
end
