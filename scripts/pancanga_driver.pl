#!/usr/bin/perl
# Calls the unmodified routines of PANCANGA 3.14 (M. Yano and M. Fushimi). The program itself is not redistributed.
# Usage: perl pancanga_driver.pl PATH_TO_PANCANGA SYSTEM < julian_dates_of_0h_local_midnight
# Prints: jd ahargana_at_sunrise mean_sun mean_moon apogee node true_sun true_moon tithi adhika month (0 = Caitra)
$pancanga_as_sub = 1;
my ($path, $system) = @ARGV;
@ARGV = ();
require $path;
$SelectedSystem = $system;
while (my $line = <STDIN>) {
    chomp $line;
    ($year, $month, $day) = &JulianDay_to_ModernDate($line);
    $day = int($day);
    $want = $line;
    &calculations;
    my $got = &ModernDate_to_JulianDay($year, $month, $day);
    my $leap = (&trunc($clong / 30) == &trunc($nclong / 30)) ? 1 : 0;
    printf "%.1f %.10f %.10f %.10f %.10f %.10f %.10f %.10f %.8f %d %d\n", $got, $ahar, $mslong, $mllong,
        $PlanetMeanPosition{'Candrocca'}, $PlanetMeanPosition{'Rahu'}, $tslong, $tllong, $tithi, $leap, $masa_num;
}
