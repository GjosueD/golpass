// Cada club conserva su escudo aunque se escriba su nombre corto o sin tildes.
const clubes = [
  ['Barcelona SC', 'BSC', 'Barcelona Sporting Club', 'Barcelona', 'BSC'],
  ['Emelec', 'CSE', 'Club Sport Emelec', 'CS Emelec', 'CSE'],
  ['Aucas', 'SDA', 'Sociedad Deportiva Aucas', 'SD Aucas'],
  ['Liga de Quito', 'LDU', 'LDU Quito', 'Liga Deportiva Universitaria', 'Liga Deportiva Universitaria de Quito', 'LDU', 'LDUQ', 'Liga'],
  ['Leones FC', 'leonesb2025', 'Leones'],
  ['Delfín SC', 'DSC', 'Delfín', 'Delfín Sporting Club'],
  ['Deportivo Cuenca', 'DCUENCA', 'Club Deportivo Cuenca', 'Cuenca'],
  ['Universidad Católica', 'CATOLICA', 'Club Universidad Católica', 'U Católica'],
  ['Macará', 'MACARA', 'Club Deportivo Macará'],
  ['Independiente del Valle', 'IDV', 'Club Independiente del Valle', 'Ind del Valle', 'IDV'],
  ['Técnico Universitario', 'TUNIVERSITARIO', 'Club Técnico Universitario'],
  ['Orense SC', 'ORENSE', 'Orense', 'Orense Sporting Club'],
  ['Manta FC', 'manta', 'Manta Fútbol Club', 'Manta'],
  ['Mushuc Runa', 'mushuc2', 'Mushuc Runa SC', 'Mushuc Runa Sporting Club'],
  ['Guayaquil City', 'guayaquilcity', 'Guayaquil City FC'],
  ['Libertad FC', 'libertad', 'Libertad', 'Libertad Fútbol Club'],
  ['9 de Octubre', '9octubre', 'Nueve de Octubre'],
  ['Cumbayá FC', 'CUMBAYA', 'Cumbayá', 'Cumbayá Fútbol Club'],
  ['22 de Julio', '22juliob', '22 de Julio FC', '22 de Julio Fútbol Club'],
  ['San Antonio FC', 'sanantonioBc', 'San Antonio', 'San Antonio Fútbol Club'],
  ['El Nacional', 'EL-NACIONAL', 'Club Deportivo El Nacional', 'CD El Nacional'],
  ['Liga de Portoviejo', 'ligaportoviejo', 'LDU Portoviejo', 'Liga Deportiva Universitaria de Portoviejo'],
  ['Independiente Juniors', 'independientejuniors'],
  ['Atlético FC', 'ATLETICO-FC', 'Club Atlético FC'],
  ['Cuenca Juniors', 'cuencajrs', 'Cuenca Jrs', 'Club de Fútbol Cuenca Jrs'],
  ['Gualaceo SC', 'gualaceo', 'Gualaceo', 'Gualaceo Sporting Club'],
  ['Deportivo Santo Domingo', 'deportivoStoDomingo@2x'],
  ['Vinotinto FC', 'vinotintoA', 'Vinotinto', 'Vinotinto FC Ecuador', 'Vinotinto de Ecuador'],
]

const normalizar = valor => valor.normalize('NFD').toLowerCase().replace(/[^a-z0-9]/g, '')
const indice = new Map()
for (const [nombre, archivo, ...alias] of clubes) {
  for (const variante of [nombre, ...alias]) {
    indice.set(normalizar(variante), {nombre, archivo})
  }
  document.querySelector('#clubes').append(new Option(nombre, nombre))
}

export function buscarClub(nombre) {
  return indice.get(normalizar(nombre))
}
