% Modelo inicial de posicion angular: dos PID y dos plantas aproximadas.
% Ejecutar una vez para reconstruir el SLX y sus resultados.
carpeta = fileparts(mfilename('fullpath'));
cd(carpeta);
datos = jsondecode(fileread(fullfile(carpeta,'..','Calculo_Dinamica','resultados.json')));
M0 = datos.M_samples(1).M_kgm2;
J = diag(M0)'; % Inercias estimadas en CAD, postura q2=0. No identificadas.
B = [0.01 0.002]; % Friccion viscosa SUPUESTA, N m s/rad.
limite = [0.2 0.04]; % Par de salida SUPUESTO, no capacidad certificada del motor.
referencia = [20 15]; % Grados; prueba virtual, no limites autorizados del robot.
perturbacion = [0.01 0.002]; % N m, escalon de carga a los 8 s.
Kp=zeros(1,2); Ki=Kp; Kd=Kp; N=Kp;
for k=1:2
    if license('test','Control_Toolbox') && exist('pidtune','file')
        G=tf(1,[J(k) B(k) 0]);
        C=pidtune(G,'PIDF',3); % Ajuste del modelo aproximado, ancho de banda 3 rad/s.
        Kp(k)=C.Kp; Ki(k)=C.Ki; Kd(k)=C.Kd; N(k)=1/C.Tf;
    else
        % Reutilizar el ajuste comprobado si solo hay MATLAB y Simulink.
        tabla=readtable(fullfile(carpeta,'ganancias_PID.csv'));
        Kp(k)=tabla.Kp(k); Ki(k)=tabla.Ki(k); Kd(k)=tabla.Kd(k); N(k)=tabla.N(k);
    end
end
modelo='DrinkBot_PID_Basico';
if bdIsLoaded(modelo), close_system(modelo,0); end
new_system(modelo);
load_system('simulink');
set_param(modelo,'StopTime','20','Solver','ode45','MaxStep','0.01', ...
    'RelTol','1e-6','AbsTol','1e-8','ReturnWorkspaceOutputs','on');
mw=get_param(modelo,'ModelWorkspace');
parametros=struct('J',J,'B',B,'Kp',Kp,'Ki',Ki,'Kd',Kd,'N',N, ...
    'limite',limite,'referencia',referencia,'perturbacion',perturbacion);
campos=fieldnames(parametros);
for i=1:numel(campos), assignin(mw,campos{i},parametros.(campos{i})); end
for k=1:2
    suf=num2str(k); y=150+(k-1)*330;
    bloque=@(nombre) [modelo '/' nombre '_' suf];
    add_block('simulink/Sources/Step',bloque('Objetivo_grados'), ...
        'Time','0.5','After',['referencia(' suf ')'],'Position',[35 y 75 y+35]);
    add_block('simulink/Math Operations/Gain',bloque('Grados_a_rad'), ...
        'Gain','pi/180','Position',[115 y 175 y+35]);
    add_block('simulink/Math Operations/Sum',bloque('Error'), ...
        'Inputs','+-','Position',[220 y 245 y+35]);
    add_block('simulink/Continuous/PID Controller',bloque('PID'), ...
        'P',['Kp(' suf ')'],'I',['Ki(' suf ')'],'D',['Kd(' suf ')'], ...
        'N',['N(' suf ')'],'LimitOutput','on', ...
        'UpperSaturationLimit',['limite(' suf ')'], ...
        'LowerSaturationLimit',['-limite(' suf ')'], ...
        'AntiWindupMode','clamping','Position',[290 y-5 380 y+40]);
    add_block('simulink/Math Operations/Sum',bloque('Par_neto'), ...
        'Inputs','+-','Position',[440 y 465 y+35]);
    add_block('simulink/Sources/Step',bloque('Carga_Nm'), ...
        'Time','8','After',['perturbacion(' suf ')'], ...
        'Position',[350 y-85 390 y-50]);
    add_block('simulink/Continuous/Transfer Fcn',bloque('Planta_aproximada'), ...
        'Numerator','1','Denominator',['[J(' suf ') B(' suf ') 0]'], ...
        'Position',[515 y-5 650 y+40]);
    add_block('simulink/Math Operations/Gain',bloque('Rad_a_grados'), ...
        'Gain','180/pi','Position',[695 y 755 y+35]);
    add_block('simulink/Signal Routing/Mux',bloque('Comparacion'), ...
        'Inputs','2','Position',[800 y-5 805 y+65]);
    add_block('simulink/Sinks/Scope',bloque('Posicion_grados'), ...
        'Position',[850 y+5 895 y+50]);
    add_block('simulink/Sinks/To Workspace',bloque('Registro_posicion'), ...
        'VariableName',['posicion' suf],'SaveFormat','Timeseries', ...
        'Position',[840 y+95 950 y+125]);
    add_block('simulink/Sinks/To Workspace',bloque('Registro_par'), ...
        'VariableName',['par' suf],'SaveFormat','Timeseries', ...
        'Position',[430 y+115 540 y+145]);
    conexiones={'Objetivo_grados/1','Grados_a_rad/1';'Grados_a_rad/1','Error/1'; ...
        'Error/1','PID/1';'PID/1','Par_neto/1';'Carga_Nm/1','Par_neto/2'; ...
        'Par_neto/1','Planta_aproximada/1';'Planta_aproximada/1','Rad_a_grados/1'; ...
        'Planta_aproximada/1','Error/2';'Objetivo_grados/1','Comparacion/1'; ...
        'Rad_a_grados/1','Comparacion/2';'Comparacion/1','Posicion_grados/1'; ...
        'Comparacion/1','Registro_posicion/1';'PID/1','Registro_par/1'};
    for n=1:size(conexiones,1)
        partes=split(conexiones{n,1},'/'); origen=[partes{1} '_' suf '/' partes{2}];
        partes=split(conexiones{n,2},'/'); destino=[partes{1} '_' suf '/' partes{2}];
        add_line(modelo,origen,destino,'autorouting','on');
    end
end
nota=Simulink.Annotation(modelo,sprintf(['DRINKBOT | PID BASICO | BASE FIJA SIN PISTON\n' ...
    'Dos articulaciones aproximadas: G(s)=1/(J*s^2+B*s).\n' ...
    'J: estimacion CAD q2=0; B y limites de par: supuestos.\n' ...
    'Acoplamiento, electronica del motor, holgura y vision pendientes.\n' ...
    'Referencia a 0.5 s; carga a 8 s. PID con limite y anti-windup.\n' ...
    'Abrir Posicion_grados_1 o _2 para comparar objetivo y respuesta.']));
nota.Position=[35 15 950 115];
set_param(modelo,'Location',[30 50 1200 850]);
save_system(modelo,fullfile(carpeta,[modelo '.slx']));
salida=sim(modelo);
save('resultados_simulacion.mat','salida','parametros','M0');
ganancias=table((1:2)',J',B',Kp',Ki',Kd',N',limite', ...
    'VariableNames',{'Articulacion','J_kgm2','B_supuesto','Kp','Ki','Kd','N','Limite_Nm_supuesto'});
writetable(ganancias,'ganancias_PID.csv');
fig=figure('Visible','off','Position',[50 50 1200 850]);
tiledlayout(3,2,'TileSpacing','compact');
metricas=struct([]);
for k=1:2
    p=salida.get(['posicion' num2str(k)]); u=salida.get(['par' num2str(k)]);
    t=p.Time; r=p.Data(:,1); q=p.Data(:,2); e=r-q;
    tramo=t>=0.5 & t<8;
    tiempos=t(tramo)-0.5; posiciones=q(tramo);
    sobreimpulso=max(0,(max(posiciones)-referencia(k))/referencia(k))*100;
    fuera=find(abs(posiciones-referencia(k))>0.02*abs(referencia(k)),1,'last');
    establecimiento=NaN;
    if isempty(fuera), establecimiento=0;
    elseif fuera<numel(tiempos), establecimiento=tiempos(fuera+1); end
    metricas(k).articulacion=k;
    metricas(k).sobreimpulso_porcentaje=sobreimpulso;
    metricas(k).establecimiento_2porciento_s=establecimiento;
    metricas(k).error_final_grados=abs(e(end));
    metricas(k).par_maximo_Nm=max(abs(u.Data));
    assert(all(isfinite(q)) && abs(e(end))<0.2,'Respuesta nominal no aceptable');
    assert(max(abs(u.Data))<=limite(k)+1e-7,'Saturacion incorrecta');
    nexttile(k); plot(t,r,'--',t,q,'LineWidth',1.4); grid on;
    title(sprintf('Articulacion %d',k)); ylabel('Posicion (grados)');
    legend('Objetivo','Respuesta','Location','southeast');
    nexttile(k+2); plot(t,e,'LineWidth',1.3); grid on; ylabel('Error (grados)');
    nexttile(k+4); plot(u.Time,u.Data,'LineWidth',1.3); grid on;
    ylabel('Par de salida (N m)'); xlabel('Tiempo (s)');
end
sgtitle('DrinkBot - PID sobre planta aproximada (simulacion)');
exportgraphics(fig,'respuesta_PID.png','Resolution',150);
savefig(fig,'respuesta_PID.fig'); close(fig);
% Comprobacion de sensibilidad: cambiar solo la inercia, conservar el PID.
sensibilidad=struct([]);
for n=1:2
    factores=[0.5 1.5]; factor=factores(n);
    entrada=Simulink.SimulationInput(modelo);
    entrada=entrada.setVariable('J',J*factor,'Workspace',modelo);
    variante=sim(entrada);
    sensibilidad(n).factor_inercia=factor;
    for k=1:2
        p=variante.get(['posicion' num2str(k)]);
        err=abs(p.Data(end,1)-p.Data(end,2));
        sensibilidad(n).error_final_grados(k)=err;
        assert(all(isfinite(p.Data(:))) && err<0.2,'Revisar sensibilidad a J');
    end
end
informe=struct('modelo','Aproximacion diagonal CAD, no identificacion fisica', ...
    'metricas',metricas,'sensibilidad',sensibilidad);
fid=fopen('verificacion_PID.json','w'); fprintf(fid,'%s',jsonencode(informe,PrettyPrint=true)); fclose(fid);
print(['-s' modelo],'-dpng','-r120','diagrama_PID.png');
disp(ganancias); disp(informe);
fprintf('\nPID creado y simulacion comprobada: %s\n',fullfile(carpeta,[modelo '.slx']));
